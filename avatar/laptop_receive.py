"""Laptop receive path for the NVIDIA fMP4 viewer stream.

helpers.py starts this with each speech run. It pulls /stream.mp4 from the
NVIDIA server, writes every init and fragment packet with arrival timestamps,
splits each fragment into audio and video track packets, then serves the same
packets to Chrome on the laptop viewer. Logging happens before Chrome sees a
packet. A hang still leaves the flushed packet files.
"""
import collections
import http.server
import struct
import threading
import time
import urllib.request

from run_log import RUN, log

LAPTOP_VIEWER_HOST = "127.0.0.1"
LAPTOP_VIEWER_PORT = 8080
AVATAR_HTTP_PORT = 8080


def _read_box_header(buf, offset):
    size = struct.unpack(">I", buf[offset : offset + 4])[0]
    btype = buf[offset + 4 : offset + 8]
    header = 8
    if size == 1:
        if offset + 16 > len(buf):
            return None
        size = struct.unpack(">Q", buf[offset + 8 : offset + 16])[0]
        header = 16
    elif size == 0:
        return None
    if size < header:
        raise RuntimeError(f"BMFF box {btype!r} has size {size}")
    return size, btype, header


def _iter_complete_boxes(buf):
    offset = 0
    end = len(buf)
    while offset + 8 <= end:
        parsed = _read_box_header(buf, offset)
        if parsed is None:
            break
        size, btype, header = parsed
        if offset + size > end:
            break
        yield btype, buf[offset : offset + size], buf[offset + header : offset + size]
        offset += size


def _iter_child_boxes(payload):
    offset = 0
    end = len(payload)
    while offset + 8 <= end:
        parsed = _read_box_header(payload, offset)
        if parsed is None:
            raise RuntimeError("truncated child BMFF box")
        size, btype, header = parsed
        if offset + size > end:
            raise RuntimeError(f"child BMFF box {btype!r} overruns parent")
        yield btype, payload[offset + header : offset + size]
        offset += size


def _parse_tracks(init_segment):
    tracks = {}
    for btype, _box, payload in _iter_complete_boxes(init_segment):
        if btype != b"moov":
            continue
        trex_defaults = {}
        for ctype, child in _iter_child_boxes(payload):
            if ctype == b"mvex":
                for ttype, trex in _iter_child_boxes(child):
                    if ttype != b"trex":
                        continue
                    track_id = struct.unpack(">I", trex[4:8])[0]
                    trex_defaults[track_id] = struct.unpack(">I", trex[16:20])[0]
            if ctype != b"trak":
                continue
            track_id = None
            timescale = None
            handler = None
            for ttype, trak_child in _iter_child_boxes(child):
                if ttype == b"tkhd":
                    version = trak_child[0]
                    track_id = struct.unpack(">I", trak_child[20:24] if version == 1 else trak_child[12:16])[0]
                if ttype != b"mdia":
                    continue
                for htype, mdia_child in _iter_child_boxes(trak_child):
                    if htype == b"mdhd":
                        version = mdia_child[0]
                        timescale = struct.unpack(">I", mdia_child[20:24] if version == 1 else mdia_child[12:16])[0]
                    elif htype == b"hdlr":
                        handler = mdia_child[8:12]
            tracks[track_id] = {
                "handler": handler,
                "timescale": timescale,
                "default_sample_size": trex_defaults.get(track_id, 0),
            }
        for track_id, default_size in trex_defaults.items():
            if track_id in tracks and tracks[track_id]["default_sample_size"] == 0:
                tracks[track_id]["default_sample_size"] = default_size
    video = [tid for tid, info in tracks.items() if info["handler"] == b"vide"]
    audio = [tid for tid, info in tracks.items() if info["handler"] == b"soun"]
    if len(video) != 1 or len(audio) != 1:
        raise RuntimeError("fMP4 init segment must have one video track and one audio track")
    return tracks, video[0], audio[0]


def _parse_tfhd(payload):
    flags = int.from_bytes(payload[1:4], "big")
    track_id = struct.unpack(">I", payload[4:8])[0]
    pos = 8
    if flags & 0x000001:
        pos += 8
    if flags & 0x000002:
        pos += 4
    default_duration = None
    default_size = None
    if flags & 0x000008:
        default_duration = struct.unpack(">I", payload[pos : pos + 4])[0]
        pos += 4
    if flags & 0x000010:
        default_size = struct.unpack(">I", payload[pos : pos + 4])[0]
        pos += 4
    return track_id, default_duration, default_size, flags


def _parse_tfdt(payload):
    version = payload[0]
    if version == 1:
        return struct.unpack(">Q", payload[4:12])[0]
    return struct.unpack(">I", payload[4:8])[0]


def _parse_trun(payload, default_sample_size):
    flags = int.from_bytes(payload[1:4], "big")
    sample_count = struct.unpack(">I", payload[4:8])[0]
    pos = 8
    data_offset = None
    if flags & 0x000001:
        data_offset = struct.unpack(">i", payload[pos : pos + 4])[0]
        pos += 4
    if flags & 0x000004:
        pos += 4
    sizes = []
    for _ in range(sample_count):
        if flags & 0x000100:
            pos += 4
        if flags & 0x000200:
            sizes.append(struct.unpack(">I", payload[pos : pos + 4])[0])
            pos += 4
        else:
            if not default_sample_size:
                raise RuntimeError("trun sample size is missing")
            sizes.append(default_sample_size)
        if flags & 0x000400:
            pos += 4
        if flags & 0x000800:
            pos += 4
    if data_offset is None:
        raise RuntimeError("trun data offset is missing")
    return data_offset, sizes


def split_fragment(fragment, tracks, video_track_id, audio_track_id):
    audio = bytearray()
    video = bytearray()
    media_time_s = None
    moof = None
    for btype, box, _payload in _iter_complete_boxes(fragment):
        if btype == b"moof":
            moof = box
    if moof is None:
        raise RuntimeError("fragment is missing moof")
    for btype, payload in _iter_child_boxes(moof[8:]):
        if btype != b"traf":
            continue
        track_id = None
        default_size = None
        decode_time = None
        data_offset = None
        sizes = None
        for ftype, box in _iter_child_boxes(payload):
            if ftype == b"tfhd":
                track_id, _duration, default_size, _flags = _parse_tfhd(box)
            elif ftype == b"tfdt":
                decode_time = _parse_tfdt(box)
            elif ftype == b"trun":
                fallback = default_size if default_size is not None else tracks[track_id]["default_sample_size"]
                data_offset, sizes = _parse_trun(box, fallback)
        cursor = data_offset
        samples = bytearray()
        for size in sizes:
            samples.extend(fragment[cursor : cursor + size])
            cursor += size
        if track_id == audio_track_id:
            audio.extend(samples)
        elif track_id == video_track_id:
            video.extend(samples)
            media_time_s = decode_time / float(tracks[track_id]["timescale"])
        else:
            raise RuntimeError(f"fragment has unknown track {track_id}")
    if media_time_s is None:
        raise RuntimeError("fragment is missing video tfdt")
    return bytes(audio), bytes(video), media_time_s


class _ViewerClient:
    def __init__(self):
        self.queue = collections.deque()
        self.cond = threading.Condition()
        self.closed = False

    def push(self, packet):
        with self.cond:
            if self.closed:
                return
            self.queue.append(packet)
            self.cond.notify()

    def close(self):
        with self.cond:
            self.closed = True
            self.cond.notify_all()

    def pop(self, timeout=1.0):
        with self.cond:
            if not self.queue and not self.closed:
                self.cond.wait(timeout=timeout)
            if self.queue:
                return self.queue.popleft()
            if self.closed:
                return None
            return b""


class LaptopReceiveLogger:
    """Pull NVIDIA /stream.mp4, log packets, serve Chrome from the laptop."""

    def __init__(self, avatar_host, avatar_http_port=AVATAR_HTTP_PORT, viewer_port=LAPTOP_VIEWER_PORT):
        self.avatar_host = avatar_host
        self.avatar_http_port = int(avatar_http_port)
        self.viewer_port = int(viewer_port)
        self.upstream = f"http://{self.avatar_host}:{self.avatar_http_port}"
        self.codecs = None
        self.init_packet = None
        self.latest_fragment = None
        self.tracks = None
        self.video_track_id = None
        self.audio_track_id = None
        self.failed = None
        self.last_fragment_unix = None
        self._logged_first_fragment = False
        self._lock = threading.Lock()
        self._viewers = set()
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._resp = None
        self._thread = None
        self._httpd = None
        self._http_thread = None

    def start(self):
        log(
            f"Laptop receive pulling {self.upstream}/stream.mp4",
            tag="RECV",
            event="receive_start",
            data={"upstream": self.upstream, "viewer_port": self.viewer_port},
        )
        self._thread = threading.Thread(target=self._run, name="LaptopReceive", daemon=True)
        self._thread.start()
        if not self._ready.wait(10.0):
            self.stop()
            raise TimeoutError(f"NVIDIA viewer stream {self.upstream}/stream.mp4 did not start")
        if self.failed is not None:
            self.stop()
            raise ConnectionError(f"NVIDIA viewer stream {self.upstream}/stream.mp4 failed") from self.failed
        self._httpd = http.server.ThreadingHTTPServer((LAPTOP_VIEWER_HOST, self.viewer_port), self._handler())
        self._http_thread = threading.Thread(target=self._httpd.serve_forever, name="LaptopViewer", daemon=True)
        self._http_thread.start()
        log(
            f"Laptop viewer http://{LAPTOP_VIEWER_HOST}:{self.viewer_port}/",
            tag="RECV",
            event="receive_viewer_ready",
            data={"viewer": f"http://{LAPTOP_VIEWER_HOST}:{self.viewer_port}/"},
        )
        print(f"Laptop viewer http://{LAPTOP_VIEWER_HOST}:{self.viewer_port}/", flush=True)

    def stop(self):
        log("Laptop receive stopping", tag="RECV", event="receive_stop")
        self._stop.set()
        resp = self._resp
        if resp is not None:
            resp.close()
        with self._lock:
            viewers = list(self._viewers)
        for viewer in viewers:
            viewer.close()
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=5.0)
        if self._http_thread is not None:
            self._http_thread.join(timeout=5.0)

    def _handler(self):
        owner = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def do_GET(self):
                path = self.path.split("?", 1)[0]
                if path == "/" or path == "/index.html":
                    owner._proxy(self, "/")
                    return
                if path == "/caption" or path == "/health":
                    owner._proxy(self, path)
                    return
                if path == "/stream.mp4":
                    owner._serve_stream(self)
                    return
                self.send_response(404)
                self.send_header("Connection", "close")
                self.end_headers()

        return Handler

    def _proxy(self, handler, path):
        with urllib.request.urlopen(self.upstream + path, timeout=5.0) as resp:
            body = resp.read()
            handler.send_response(200)
            handler.send_header("Content-Type", resp.headers.get("Content-Type", "application/octet-stream"))
            handler.send_header("Content-Length", str(len(body)))
            handler.send_header("Cache-Control", "no-store")
            handler.send_header("Connection", "close")
            handler.end_headers()
            handler.wfile.write(body)

    def _serve_stream(self, handler):
        viewer = _ViewerClient()
        with self._lock:
            self._viewers.add(viewer)
            init_packet = self.init_packet
            latest_fragment = self.latest_fragment
            codecs = self.codecs
        try:
            handler.send_response(200)
            handler.send_header("Content-Type", "video/mp4")
            handler.send_header("Cache-Control", "no-store, no-cache")
            handler.send_header("X-Avatar-Codecs", codecs)
            handler.send_header("Connection", "close")
            handler.end_headers()
            handler.wfile.write(init_packet)
            if latest_fragment is not None:
                handler.wfile.write(latest_fragment)
            handler.wfile.flush()
            while not self._stop.is_set():
                packet = viewer.pop(timeout=1.0)
                if packet is None:
                    break
                if not packet:
                    continue
                handler.wfile.write(packet)
                handler.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            viewer.close()
            with self._lock:
                self._viewers.discard(viewer)

    def _emit_packet(self, packet, kind, unix, media_time_s):
        if kind == "fragment":
            audio, video, media_time_s = split_fragment(
                packet, self.tracks, self.video_track_id, self.audio_track_id
            )
            RUN.write_recv_packet(packet, kind, unix=unix, media_time_s=media_time_s)
            RUN.write_recv_audio(audio, unix=unix, media_time_s=media_time_s)
            RUN.write_recv_video(video, unix=unix, media_time_s=media_time_s)
        else:
            RUN.write_recv_packet(packet, kind, unix=unix, media_time_s=media_time_s)
        with self._lock:
            if kind == "init":
                self.init_packet = packet
            elif kind == "fragment":
                self.latest_fragment = packet
                self.last_fragment_unix = unix
            viewers = list(self._viewers)
            first_fragment = kind == "fragment" and not self._logged_first_fragment
            if first_fragment:
                self._logged_first_fragment = True
        if kind == "init":
            log(
                "Laptop receive init packet",
                tag="RECV",
                event="receive_init",
                data={"unix": unix, "bytes": len(packet)},
            )
        elif first_fragment:
            log(
                f"Laptop receive first fragment media_time_s={media_time_s}",
                tag="RECV",
                event="receive_first_fragment",
                data={"unix": unix, "media_time_s": media_time_s, "bytes": len(packet)},
            )
        if kind == "fragment":
            for viewer in viewers:
                viewer.push(packet)
        return media_time_s

    def _run(self):
        pending_ftyp = b""
        pending_moof = b""
        buf = b""
        try:
            self._resp = urllib.request.urlopen(self.upstream + "/stream.mp4", timeout=5.0)
            self.codecs = self._resp.headers.get("X-Avatar-Codecs")
            log(
                f"Laptop receive stream opened codecs={self.codecs}",
                tag="RECV",
                event="receive_stream_open",
                data={"codecs": self.codecs},
            )
            if not self.codecs:
                raise RuntimeError("NVIDIA /stream.mp4 is missing X-Avatar-Codecs")
            while not self._stop.is_set():
                chunk = self._resp.read(65536)
                if not chunk:
                    break
                buf += chunk
                offset = 0
                while offset + 8 <= len(buf):
                    parsed = _read_box_header(buf, offset)
                    if parsed is None:
                        break
                    size, btype, _header = parsed
                    if offset + size > len(buf):
                        break
                    box = buf[offset : offset + size]
                    offset += size
                    unix = time.time()
                    if btype == b"ftyp":
                        pending_ftyp = box
                    elif btype == b"moov":
                        init_packet = pending_ftyp + box
                        self.tracks, self.video_track_id, self.audio_track_id = _parse_tracks(init_packet)
                        self._emit_packet(init_packet, "init", unix, None)
                        pending_ftyp = b""
                        self._ready.set()
                    elif btype == b"moof":
                        pending_moof = box
                    elif btype == b"mdat" and pending_moof:
                        fragment = pending_moof + box
                        pending_moof = b""
                        self._emit_packet(fragment, "fragment", unix, None)
                    else:
                        RUN.write_recv_packet(box, btype.decode("ascii"), unix=unix, media_time_s=None)
                buf = buf[offset:]
        except Exception as error:
            if not self._stop.is_set():
                self.failed = error
                log(
                    f"Laptop receive failed: {type(error).__name__}: {error}",
                    level="ERROR",
                    tag="RECV",
                    event="receive_failed",
                    data={"error": f"{type(error).__name__}: {error}"},
                )
                self._ready.set()
        finally:
            if self._resp is not None:
                self._resp.close()
                self._resp = None
            self._ready.set()
