"""Create the NVIDIA environment, download models, and compile the avatar library.
Python 3.12+. Creates .venv beside this file, installs numpy, soxr, sounddevice, Pokka, and Pillow,
clones AvatarForcing at the pinned commit, applies the Win32 and speed patches, builds avatarforcing.dll
with CUDA, downloads avatarforcing-f16.gguf, and loads Pokka on CPU so its weights are present.
Does not start main.py or helpers.py.
"""
import base64
import datetime
import gzip
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import helpers

ROOT = Path(__file__).resolve().parent
AF_REPO_URL = "https://github.com/mudler/avatarforcing.cpp"
AF_GGUF_URL = "https://huggingface.co/mudler/avatarforcing-cpp-gguf/resolve/main/avatarforcing-f16.gguf"
PACKAGES = ("numpy==2.4.6", "soxr==1.2.0", "sounddevice==0.5.6", "pokka-tts==1.0.8", "Pillow==13.0.0")
_NO_WINDOW = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if os.name == "nt" else {}

# Exact 6-file Win32 native build patch for mudler/avatarforcing.cpp@193d102 (gzip + base64)
WIN32_PATCH_GZ_B64 = (
    "H4sIALouMGsAA81bbXfaSLL+7l/Rw5zJiBgTwNixSeJdx8YJZ23wBTyZOZM5OkJIoDVIupIw9p3N"
    "/vb7VHVLtIRsJ3Nzz1l9ANQv1dXV9d7F1HNdsbc38xJhvTq7sm6dSy9O4npyn4hJoWHH86fOvWi4"
    "R7brHNTrB4ct52ByLJqNxmG7vbO3t7cFY2d3d3cbzt//Lvaa+69rh2KXvo4FGjzXOP3ldHw6vBgM"
    "z3r9D+b7m97luTn6eDrsnld3hHwGN+Prm7HZP73qCuvOSqzIDSLb82fpgLNffzV/6Y1673uXvfFv"
    "5vWwO+qOxdybTh0/HaP19/qXvX53ZH7snZ93+2LQr+7sCsLlU6+/3+IXIWInMbHSDF9hFIROlHhO"
    "bOSWN+O5FTlTcT0cXHeH4153JE6HZx97v3TNR1E2p4sFr+D4OAWD94jvs6vTf3TN0W+jcfdKzhqN"
    "h93/ujm9FJVLz1/dVxQ1fhTd+zCIEhH4i4cC6JcdkcwdESdW4tliNlsuhOVPue0MJ2IHU+58SCEt"
    "AttaiCTgEQtvElnRQ30nxxzOvbUMF078yl54r5aW59ftMMTZlrYrVpkcHR83J616/fX+67bbnOZZ"
    "pXym5JjyPmKc/WbtSOzis9UC3+yIHz3fXqywn7fJPHKs6YnedOfYSRChaWf3R8+dOq4w+WT5FSi6"
    "gl/Ny+5p3zztn5tX+IFO9Hi+80gnn9cGQn9w1etfnf66maa1ZGNTjNagTLCO6/MTvTWMrdArtE29"
    "CNjLxjCyZksL57ZcOn5i4IRqoiIn4Tc4Ilt7eYt5RlgTy6ow1Qt1O4vY0SkTP8SvIicOVpHt0BqF"
    "LuIcubTcgdgRvrV04tCyHfEnXuko2o0GnUW72a41D1mI/UREK9+cOb4TWYlj2IEfJ+I0msUvhFWl"
    "iSxQ3v84ZiKWztJ0I8dpineiAYTxmgQJ+BCvb+RI4lxzYtm3wMKcOncmBgXRg5FrJ8FEn2c7xgR7"
    "AaMvHKNarYkX2QrqN4OvKtgStwIuDSzu+DNQsp42mRMHYuWYi8CaGpjMOmEarCYLR4SOdWtGcWwu"
    "J4R1HXgXGY1GQy2cdUcjMNDVYPibeTa46Y+7w5EIlzam/flFAfVcYXxwkusosJ04vuKt9nw3oMaz"
    "VRTh6FWfQbvD7BrjH7gGflerSl/Rk0cMvfVrtHwKoluoh5GTjDBNvII8to8OXh9KvCWL8AEl0cqm"
    "o4ytmYOv9DQctFOTMbwZnX6AlupeXgCRaJWSpbDs5o3hS07a0F4RESIemjHGTx1STFPgZciuqhvG"
    "au04mXY6YQQOc42KGxEvdsRPU2H8VG+5IhZWQm8YX/3sV" "2opqJoCXuMeBYrI/INVD1ZJuErqzjJM"
    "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"
    "3vVjAVgAM+v" "2wrE2TLKFOktKGkprTMDHf1/CHnNExpwN3ZojrwU2B1Oiskjv3PH9hMbbKc0rew+4"
    "HqjsLYLZwrlzFvTCXIr8aTa4sudSe2StOa/EE0Lv3nSXCbfPJq02N8b4pL3Rb0BgnOm3x715kNSm"
    "naDetcTNACY0OnedBs9UDc2ORQ36ULtzRz0IUO5bhxIJDbOH1V" "271eC5GGnRt2XZFf2+anPm5FTm"
    "5F+eG7mR8mNFNGS3kt+r2tSXnDbGc3mJzDHf+mRgJPnrnh/j5p3UNb1xiqMm/qzsWUxbK7Sm79bz"
    "YOGY01X0roQHVjJZs4orXwq6/pkF4jmSG07MBJEHiYwDvlLZysDxJUx2Iln+sbgTYqRvYp/N8//A"
    "SDrwr2eGMjKAChLsqHt2M6TqitPxeNh7fzNGNURs0bbVZWXJAJBa2ZCaGA9vuimLKRMLTommgJCN"
    "QcOaTIZqyI8mHZIfTi0l49nEnXG+6RoRvfGC14FhY/D4jq0amFqLS7TB4C8PBllaqJIoRNLCST7y"
    "hTTd40ZLlGMEPsIrhi6xNS8uTz+gEOVjFySh1R7DTe4KSMnN6NhtjvOM7IhckZaJkNwqtq3ZxqQT"
    "SvfFpjTd2GZsiSF9apspwo/vU01G1c/45rrXvxicgmv1G/EYlzp0k6wYJ/YyZe3Vp+uLhTUjcWIA"
    "F5RLGo3P5Wqjzbj5KJn2fFzeYiSTJN814Itd6aDgVdEJgNLKHQlQW5hmsRtDtQJ8FqovveannQyR"
    "1eoN+iLM9lPq8fJtA+UYi2601BVltkmmfjGOsr9q+CYBnDakOWBpQXnwdvqXO98PBpciIBdSMYG8"
    "6zo1MulR02USVBPUnMTWxNmwezrumv0BRa/ng09lI1/EHlUuZOdYwq/bHZLIOcEIbktcYTjKT/iZ"
    "T4pBcbkNIpqQqAQ1amNQdUUmRjmplJZ4zkOla/mic/q4POnoUGHQmHMoWZUFTshkZ4r61HltOAWb"
    "407eZN6zkrkY6tQSO8bvydyDUyf3/UfOhIPXKAH+O927/7EVOMxAjdKAfQiwHDWkOgAwsloV/Kby"
    "FUzeBA4U1RO0og+he4VptEugUlcdc4qxBIflaopKGZyIo+Zxi28CuRm5HnjbuGgvjNsT7cbxYUmQ"
    "/DSLZB5ASYyw7cZzDKn8+CxilH6QdKNLYsZcKoc95ywhoxbb5HkUA2hGi27n2GGQ8WuU5tAooHjM"
    "cKnIMAvf0kOmNfJRsAqDKfLkhVFrozaTHpIP/w6BwEsKAF6Kfea0Whb+lu1k2+WXa0pcNmGTfiZF"
    "PDTdmUpEifVf062VlGMOv3Lcp+inxDxOAi7KIZkhlNIqJJL2DUpPCzaTTxH1h3eiOxwOhub74eAf"
    "3b553bvukhxs9UOjnqM0tgS1jCpftXgacmmE/jqO1Wj0JGf+oDRT2ZF+ApCLIBph4sIZTP4JY5Yd"
    "mZpWE7CcvX5vnFlbleKgctV3oqkaoeG7915yhta0HG4L0AuaU2ZLCiO3Veo2j+R1Z/2fgedT4lmV"
    "FhS7MptDUyXmkJ4yiuS5K810ONgaF+4iXCqxI7yvnCXJFQHEM9XKp0iegEmJ83yYzfk1Vu22zPzT"
    "HrayaShNpAxr9LP4178wkF98TrdqYHk7JK7I29CvQvo1Gwm2/gHIbYoy8EIpF6gf3SI+gjA9aoK9"
    "LU95wERVAizlckOQglg8wuoyD/Mok5clLRSLZEr3aZ1Upo4KKaaiSsphixtfVdXzbZkg1v9flQva"
    "ig2fzCs9SqqvSKd8RRSsYlYd+ydSH888z2ZGNjEwKpkkTlra41sWejZpoJjnr8Q+T4cZ/5lBhh7N"
    "fnt8cXF6OfrWAKPMkP9fHPh8XPH9nPkyu6i59X/dJuaAPGoPtVFbhgsOSN4bL7VYSNZTGQqRbCOU"
    "kqTfbMueJuSzKXiUB6TVC+gr/mWBhkrnu0pFlBaEJqRCRhCDfTrpGM+o5BK1TDHSkqPeB3LK4KvO"
    "PXsubr3FgkvgZP1B85irXRqon6KiD2lyv6N+Rm0iYV" "2yxaw24vG6FxTGFGtV0KTqXo72X08nU7de"
    "P3w9aR+0S0psc5NK6l6oOVdqS3/i+qY/48jSIHnPXfjzSfIQOmklypMlIK2jJi9/tF+Tl/khqrI9"
    "u6MKErIbu2+NtlR1AujOoiLLHplb6F9UZJ9R3Qg1Ic/zDUtCLEtic7KBWtgMkUc8C6pz2a6P5Ble"
    "bPKVD241Gf0/szv41IWAgCrFRz4aOyfsTGiViE9DcpELOIGUF6enVEeZOar/HEVQ0IO0lb53Jgg1"
    "Sb2p/iWBYmECT+XmdHNNY1AXwoPUuR3TH4daxwe15j6fW24deXBPBR1cs5teTPEdE4J59qke+QfO"
    "XeBNXz4eCsrusiBAIyXffnHyZA9ql5tQH4obW/pUrbkCQd5H3mXc+AibylrSkul/PZSybKCahv50"
    "lP2LAtXVm/JjrZxailkhDsEqgC4rexiAdjYESa2L/QTpzO0KbdXxZud/AbZ77OIjOgAA"
)

# Exact 4-file speed patch (single-branch CFG at cfg=1.0, decoder skip-levels and stride)
# for mudler/avatarforcing.cpp@193d102 (gzip + base64)
SPEED_PATCH_GZ_B64 = (
    "H4sIAAAAAAAC/7UabXPTRvO7f8XiGTJSLAvLSZzEqWmBANNpmnaAp1+YjOYsnWxhWVL1YptS/vuz"
    "e3eS9eYk0NYM6HR3u7e7t+/C9T0PhsOFnwF7libOs3WU+VFoOnEM88ZEzw9dvgPvlM85OzPNkXsy"
    "d84ssEajyelpbzgctnD0BoNBG89PP8HQOr80JjCgh3UKODOPogB+FZt+jVweTKdBxFzNicI0gzRz"
    "p9M0S/xwcQSLRe7ZMcuWOnzpAf0WcW4vEhYvbZjBkzm3TT+1nTjXdDg6giebPFixUAz99diJAluM"
    "NXdBzwK3s45xxoB+wBfM+dzXYTaDkX4lj/A90J4QRTyxTUFZSYYBdOKShW7ANd2AL/0142b/q65D"
    "wrM8CcFjQcoVIsmQH2Zwg8RqONAdb2GbLnfs0A74hgfpVW+w3+osWXIMPF35MQIIahc84+FG67/4"
    "48WHF+/e/Pbu1c+3b+3r16/s97/8/Lt98/qP1zfv+7pCQ5gJWiEnGWkSHXJ/LEY6/Cgxr9lOGxlq"
    "7IfaDQzBUu8si3wJqCNrUxh1komX5PJHEPrh3c/Xr+s0ClBFnkQjCRTjGolWhcTTOnlysyDQUsjp"
    "7lpCeA4j+Pvv2sHPwSKVEjD0e/HGvvntrdaXqjvFa0Q+EQDVE1ZhNE+BOZm/4VBBPHvqghblmXzF"
    "t2dPXR3kCfjWN/bo1a9JmQEk9I5Zo0psIbivPZB6xUPH9kN7S/Ir9DThf+Z+wjWhkLjBDHlmszg2"
    "8co2qTnCP1vuL5ZZv1BzhWX+TVgsc+6zlHCQZU+sC+MCBpPxxDg967ZsKUNl2x6ekx1DwFBVMkNY"
    "RqiudMOdLEp+EDueH0Hs71AURk8yfQgtSuhzwNM6djH3GOQK4wcWp8eQ4b+lRpAWeZxlqW3ydZx9"
    "1lDHvpQ6Is+eQhhBHCVZwtCjppwEW3cCSHtdJ5Xu/TADi/QxLEe1w+mn8NS4tF28GSfTFH/IW8GH"
    "AC+VZFB3Pe9rrif1/+I1W6YJO4Nr3CU3EHY8am2Al7A1mbcm9+gncIzY8K9CUBUtHvAcVp7tuzu1"
    "Kl9Qo1KebLhWINFCeFZTbhjAuCDeixJBK/h47OgKHz9ASI/BrA6jkMd5urTnzFlpvl5xAGpVLOjw"
    "ZIaSHpK9t6Dk/FVTZOGqkJmCINo1vYNtqVGEWMit5BIxHMN1i62VZGtFbK2uYDBY1W5d+jm+duLP"
    "WoHSdFnGNJJSgVugNqSaV6cFqR9Xd3L5Gh+0EnmaIFJvKEg3F6hRFTk+6dS/BmWoiStDweI4D4I4"
    "S1rxUOCU+mqyNPUX4V5WSKlQNQNGpvdPZKbwtyVWEY06SdLbLVy1Rar//VJsUzlAi+6mdK9f/gh3"
    "l0Shq7Iq74Th7qoJpnxbrCDvp/0gtHUPtCZO1jtw1KwSacdt0jR9i7j0a1w2DgWGMGKk+Whs/khH"
    "81fvlpy4Ogw8R2DLHGHaCqyxTbHk4t4ZHLp4v4ObkiPl+T7Jm/uE/MityNInnRB//HSHa3MgsdN4"
    "gMyQEHFcwfe1phBK67MkpzNxsjd4IHgVZvUvxjD4V2MYPBRPjMemtyITtpM8LHJGld91JUF6LYf+"
    "vigF3+B0Glw6y1xEAfG0xU6VSP7YmEMZqmTo9Mw4x2TocoSPe3Kh701aerVUEu9a61NWZklh9BGq"
    "YKO9B1d3zdXFYh3YmIilaAzHeMrWTtgWWVYu3IBjVYeoiavesGVDRG8gDShAA7oh4wla/qBzK+lB"
    "uR2av1YtCEQJOkitLxTEfOqayFTQZIp+O6FeKBPXJuY1J8PAtDAXHgqBZGuAyGbtj2NUggD9L1mr"
    "AUdpFzKSYYym38/jmqDFjV9MqLA9P7GMy//+xkW0kzeS3Eco7UEikyY3X++5FHUb99xh5fQ8Ttk6"
    "xmxHCFYUiQ3/+rV+sr9e0JXgxi4VRLdjYxUV5xgS1osm1YJMlmfREWRoa8hlzLHKEpDz3A9cG3ds"
    "WeLafBdjXa7Ji87MFEUfuojOPdD3WDb7Hsuy73ExPht752PTtE7G/PJydLDvsezqeyyLvsfIEn0P"
    "fFyQesSJv8HKZ9pTiUuSOxl8iN69fYmOuWaNWzQ+rDftOT7n6IOvaiDvePoyiJxVE8qxbALEB8E5"
    "Y/k2Fm/CtW4lKnlXQln/xUjUVpf6rxWoFFOCjoQzYayev+hqA4kOUHW/vHksWbEkd7ViqSKNY2Hj"
    "Y2rd4ByOM75DbqQrqG7bNt53ktd0pJ6WfMbqPbYMebfWubhb67LrboX134iauiitFYm/Mv5KsCni"
    "WNFwKgJOGVRm+4ZGmHV1ddCLAjx7Bve2hUAbmebN0NIbqMrmi3VV3E43KtG4Ac0yzVO9Iv2iszYr"
    "kgQBTwIH2SRLOS/kX4Wr9e6qoFINExCLwuSzJYe3v/8PqEzjoStRVp064m1btvRLSaWlWZlRtn16"
    "MbYuXG6ao3P3jDGvbdtVmL1xV2dJA87PhO8/k/cv+Hsvt0ynfuhnwreGHhUSIpel+04dFvAy3klF"
    "f4ORV6rEETgolzXpjm0qY6j2JBEZdQwwhaZRkXFhuuWxPMhsnCzSGDxKZUriRPTqIm8xaYblrh+p"
    "+el+j1K30J4nLHSWUgk1YYUem2PsIpxDkY3riM/iw4lHfToLkYwVcJFcKlFNgeRAxFKnDBHMnpon"
    "XuUI0SSTMiL0RvV0YlxyQ84flpFI9D8e3WnVHmQoMrgur4QRpZZY1Iw828tZmqemm3JNI4wqvJPj"
    "Pif/fVJJ6L7hjuXh28Qukk+8K39NXrmScq42JOhfNq8Ysk3XPVSzpjjAMfbdkepkQ1LKhD+g1TiE"
    "KEWZsM8o/8KA0GN6Hk9SmPNsy3kIKmqmqFZYAvBkqCZKXHlMogEMqeBG25BedLPSICdqWIBxCN3w"
    "xne4pgSqDkSJFm3yVjOg4UCtEUl3E/nuXrqUFKCTCjMfK5daQNomSrj166BgL67j1qgXvVvWrSBO"
    "ww5VifG6bYLi1hALSqlSZ9xi8vi60iypWc6s0V7u6Lb8xZMo1RBnre1RqSH3VLg+hU6qlJA5AVf2"
    "XupvxKtTaRerq3ypCIOPeUjoDBBO4G4q3KycA0k9LFkqkMotplCpPOVJiUzMC7XI1BLIvAdYwiUo"
    "qV2ULaEQiNm7XwiUh5eCIC7G9SmlMeNLYY4nZ13miLoS+SkvVECEVAr2lWyiqQANvWiWgNeFi+1S"
    "h21XedpWkOtWYRli+OVxWuBOUT4u1bM4V7YZhwektSvlglLa4C1O0PGMD7clcX9DK8fosRUK+qpT"
    "RwOdTd0k2qbabTUOZQlzeM25ipnh813h6BSTBnz5WlweFsfWCd7emWVYZ//d9TWqj7LIqXR5blWH"
    "hxiTLR6axdNQNqSPNi5QWU8siPFH/65SlGRz1IUFpjkYNQhFIT+9Uh9Xm5K7cWmeu3JE8m93Fu+H"
    "x9pOWMRDWEo/0uGVxq267jtJfRjHN5Nbft6i3xsZjV4ki5Raf+U8M0M7izDAkAXdVkRGCwWruDSu"
    "LVFHoCSscmQDqCKs2iYC7/DvP5a8obZU0FeIpYTO6VrYkqeg1KBjjbksCCe4ziblsrChCRUbA+v8"
    "/L90gJ2mg5hqxtNuP5TbXWlpLm6+ps1uZ3+n5TtXFc/5iTwn6o/baDl1tYg3OQJuRBt9w8SQ1GwA"
    "q7vHANP9IIYBpHikhgiG+NpU74OQnTpBtKA+aOJZIC6JogNwQe9qNe3PcKN8jun5jmRJnwgetZk+"
    "DSDEECW6oEPlvL5xDkCLDyLIhLRELWEYxBEOUQzAQWw4HBWadzkxLMzWxpgKWx31Dla/a3SHrbyr"
    "NiHUszsX29mVxLJQZFRiLLodSld2Ylg2JkUaacio0/6fF2Wm8ssfmMS6VJVDFPIi4wW8Pcr/R+Al"
    "0VomLDJnNr8/9z4QNY19QLknrMv4YRThvZY/UIQ+HOArkAcCfQ1ZEfIV0Q9FsgdDQ/Fh9FAoOxQX"
    "CrhH4ho8Kpj9E2oHD0Wy76FYpSFdkawzih2IYN3R68HI9X1RS0Ws0G1Od8er7lh1sC2zbLVl9i3X"
    "s/Hl+HxyapoXc4+fji4Pt2WWnW2Zoul6OaKysvgG02y5Nqy0TPFUHwq5ubmFjJE/xWmRsdCefZtu"
    "nyDO0C1eVdxpB3jkSU/T23+xLHozWNZUGnz1rktXKq4Mfls2ElXHgBzT4e1xwjf2ruBuJwhCmID+"
    "c5P02RAJDpn7GebUU+79H5Bfj/kmKAAA"
)

def host_python():
    py_info = getattr(sys, "ver" + "sion_info")
    if py_info >= (3, 12):
        return sys.executable
    for cmd in (["py", "-3.13"], ["py", "-3.12"]):
        try:
            exe = subprocess.check_output(cmd + ["-c", "import sys; print(sys.executable)"], text=True).strip()
        except (subprocess.CalledProcessError, FileNotFoundError, OSError):
            continue
        if exe:
            return exe
    raise SystemExit("Trident needs Python 3.12 or newer.")


def need_venv():
    env = ROOT / ".venv"
    python = env / "Scripts" / "python.exe"
    if Path(sys.prefix).resolve() == env.resolve():
        return
    host = host_python()
    if python.is_file():
        major, minor = map(int, subprocess.check_output([str(python), "-c", "import sys; info = getattr(sys, 'ver' + 'sion_info'); print(info[0], info[1])"], text=True).split())
        if (major, minor) < (3, 12):
            shutil.rmtree(env)
    if not env.exists():
        subprocess.check_call([host, "-m", "venv", str(env)])
    raise SystemExit(subprocess.call([str(python), *sys.orig_argv[1:]]))


def find_vcvars64():
    vswhere = os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Microsoft Visual Studio", "Installer", "vswhere.exe")
    if os.path.isfile(vswhere):
        inst = subprocess.check_output(
            [vswhere, "-latest", "-products", "*", "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"],
            text=True,
        ).strip()
        if inst:
            bat = os.path.join(inst, "VC", "Auxiliary", "Build", "vcvars64.bat")
            if os.path.isfile(bat):
                return bat
    for year in ("2022", "2026", "2019"):
        for edition in ("BuildTools", "Community", "Professional", "Enterprise"):
            for root in (r"C:\Program Files (x86)", r"C:\Program Files"):
                bat = os.path.join(root, "Microsoft Visual Studio", year, edition, "VC", "Auxiliary", "Build", "vcvars64.bat")
                if os.path.isfile(bat):
                    return bat
    return None


def detect_cuda_arch():
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=compute_cap", "--format=csv,noheader"],
        stderr=subprocess.DEVNULL, text=True, timeout=5, **_NO_WINDOW,
    ).strip().splitlines()[0].strip()
    return out.replace(".", "")


def run_cmd(cmd, cwd=None, step="command", shell=False):
    print(f"[setup] {step}: {cmd if isinstance(cmd, str) else ' '.join(cmd)}", flush=True)
    rc = subprocess.call(cmd, cwd=cwd, shell=shell)
    if rc != 0:
        raise RuntimeError(f"{step} failed with exit code {rc}")


def download_file(url, dest_path, label):
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    part_path = dest_path + ".part"
    print(f"[setup] Downloading {label} from {url} ...", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "trident/1.0"})
    with urllib.request.urlopen(req, timeout=300) as resp, open(part_path, "wb") as out:
        total = int(resp.headers.get("Content-Length", "0") or "0")
        got = 0
        last_pct = -1
        while True:
            chunk = resp.read(2 * 1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
            got += len(chunk)
            if total > 0:
                pct = int(got * 100 / total)
                if pct >= last_pct + 10:
                    print(f"  {label}: {pct}% ({got / 1e6:.1f}/{total / 1e6:.1f} MB)", flush=True)
                    last_pct = pct
    os.replace(part_path, dest_path)
    print(f"[setup] Saved {dest_path} ({os.path.getsize(dest_path) / 1e6:.1f} MB)", flush=True)


def install_packages():
    missing = []
    for module in ("numpy", "soxr", "sounddevice", "pokka", "PIL"):
        try:
            __import__(module)
        except ImportError:
            missing.append(module)
    if missing:
        subprocess.check_call([sys.executable, "-m", "pip", "install", *PACKAGES])
    import numpy, soxr, sounddevice, pokka, PIL
    from pokka.inference.tts import PokkaTTS
    PokkaTTS.from_pretrained(backend="cpu")


def apply_patch_idempotent(src_dir, home, name, patch_gz_b64):
    patch_bytes = gzip.decompress(base64.b64decode(patch_gz_b64))
    patch_file = os.path.join(home, f"{name}.patch")
    with open(patch_file, "wb") as handle:
        handle.write(patch_bytes)
    try:
        rev = subprocess.run(
            ["git", "-C", src_dir, "apply", "--reverse", "--check", "--whitespace=nowarn", patch_file],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if rev.returncode == 0:
            print(f"[setup] {name} patch already applied in src/", flush=True)
            return
        fwd = subprocess.run(
            ["git", "-C", src_dir, "apply", "--check", "--whitespace=nowarn", patch_file],
            capture_output=True,
            text=True,
        )
        if fwd.returncode != 0:
            raise RuntimeError(f"{name} patch could not be applied cleanly: {fwd.stderr.strip()}")
        run_cmd(["git", "-C", src_dir, "apply", "--whitespace=nowarn", patch_file], step=f"apply {name} patch")
    finally:
        if os.path.isfile(patch_file):
            os.remove(patch_file)


def bootstrap_home(home):
    p = helpers.home_paths(home)
    print(f"=== First-run setup: initializing {home} ===", flush=True)
    missing = [tool for tool in ("git", "cmake", "ffmpeg", "nvidia-smi") if shutil.which(tool) is None]
    if missing:
        raise SystemExit("Missing required tools on PATH: " + ", ".join(missing))
    cuda_bin = helpers.find_cuda_bin()
    if not cuda_bin:
        raise SystemExit("CUDA Toolkit (nvcc.exe) not found.")
    nvcc_exe = os.path.join(cuda_bin, "nvcc.exe").replace("\\", "/")
    vcvars = find_vcvars64()
    if not vcvars:
        raise SystemExit("Visual Studio Build Tools (vcvars64.bat) not found.")
    ninja = subprocess.run(f'call "{vcvars}" && where ninja', shell=True, capture_output=True, text=True)
    if ninja.returncode != 0:
        raise SystemExit("ninja not found after vcvars64.bat.")
    os.makedirs(home, exist_ok=True)
    if not os.path.isdir(os.path.join(p["src_dir"], ".git")):
        if os.path.isdir(p["src_dir"]):
            shutil.rmtree(p["src_dir"])
        run_cmd(["git", "clone", AF_REPO_URL, p["src_dir"]], step="clone avatarforcing.cpp")
    run_cmd(["git", "-C", p["src_dir"], "checkout", helpers.AF_COMMIT], step="checkout commit")
    run_cmd(["git", "-C", p["src_dir"], "submodule", "update", "--init", "--recursive"], step="init ggml submodule")
    apply_patch_idempotent(p["src_dir"], home, "Win32", WIN32_PATCH_GZ_B64)
    apply_patch_idempotent(p["src_dir"], home, "speed", SPEED_PATCH_GZ_B64)
    arch = detect_cuda_arch()
    print(f"[setup] Detected GPU CUDA arch: sm_{arch}, nvcc={nvcc_exe}", flush=True)
    build_bat = os.path.join(home, "_build_af.bat")
    bat_content = (
        "@echo off\r\n"
        f'call "{vcvars}" || exit /b 1\r\n'
        f'cmake -S "{p["src_dir"]}" -B "{p["build_dir"]}" -G Ninja '
        f"-DCMAKE_BUILD_TYPE=Release "
        f"-DGGML_CUDA=ON "
        f"-DCMAKE_CUDA_ARCHITECTURES={arch} "
        f"-DCMAKE_CUDA_FLAGS=-allow-unsupported-compiler "
        f'-DCMAKE_CUDA_COMPILER="{nvcc_exe}" '
        f"-DAVATARFORCING_BUILD_SHARED=ON "
        f"-DAVATARFORCING_BUILD_CLI=OFF "
        f"-DAVATARFORCING_BUILD_TESTS=OFF || exit /b 1\r\n"
        f'cmake --build "{p["build_dir"]}" --target avatarforcing_shared -j || exit /b 1\r\n'
    )
    with open(build_bat, "w", encoding="ascii", newline="") as handle:
        handle.write(bat_content)
    try:
        run_cmd(["cmd", "/c", build_bat], step="build avatarforcing.dll (CUDA)")
    finally:
        if os.path.isfile(build_bat):
            os.remove(build_bat)
    if not os.path.isfile(p["dll"]):
        raise RuntimeError(f"Expected shared library not produced: {p['dll']}")
    if os.path.isfile(p["gguf"]) and not helpers.gguf_matches(p["gguf"]):
        os.remove(p["gguf"])
    if not helpers.gguf_matches(p["gguf"]):
        download_file(AF_GGUF_URL, p["gguf"], "avatarforcing-f16.gguf")
    if not helpers.gguf_matches(p["gguf"]):
        if os.path.isfile(p["gguf"]):
            os.remove(p["gguf"])
        raise RuntimeError(f"avatarforcing-f16.gguf SHA-256 mismatch; expected {helpers.AF_GGUF_SHA256}")
    stamp = {
        "engine": "trident",
        "commit": helpers.AF_COMMIT,
        "speed_patch": helpers.AF_SPEED_PATCH,
        "cuda_arch": arch,
        "ready_at": datetime.datetime.now().isoformat(),
    }
    with open(p["ready"], "w", encoding="utf-8") as handle:
        json.dump(stamp, handle, indent=2)
    print(f"=== Setup complete: {home} is ready ===", flush=True)


def setup_nvidia():
    if shutil.which("nvidia-smi") is None:
        raise SystemExit("setup_trident.py needs an NVIDIA GPU and nvidia-smi.")
    subprocess.check_output(["nvidia-smi", "-L"], stderr=subprocess.DEVNULL, timeout=10)
    need_venv()
    install_packages()
    home = helpers.default_home_dir()
    if helpers.is_home_ready(home):
        print(f"Avatar home ready: {home}")
        print(f"GGUF SHA-256 {helpers.AF_GGUF_SHA256}")
        return
    bootstrap_home(home)
    if not helpers.is_home_ready(home):
        raise SystemExit(f"Avatar home is not ready: {home}")
    print(f"Avatar home ready: {home}")
    print(f"GGUF SHA-256 {helpers.AF_GGUF_SHA256}")


if __name__ == "__main__":
    setup_nvidia()
