"""
app/constants.py

"""

import re

#

# some suno songs link suno.com
"https://suno.com/song/4ba3e391-bffc-46a4-92c3-d152a8b7ebdb?sh=1tWPW1CZiUfvNYKq"
"https://suno.com/song/48e046e4-faef-47ca-bd38-0238861bdbd9?sh=mYAaHTXLRX33keym"


# AceMusic.ai songs links example

"https://acemusic.ai/song/2cejtptzy5hg"
"https://acemusic.ai/song/e2akup8t3i8c"
"https://acemusic.ai/song/ca77nehisvv2"
"https://acemusic.ai/song/5ag3ksskngex"
"https://acemusic.ai/song/w3s99kc9npbs"
"https://acemusic.ai/song/fkjfwecgdish"


"https://acemusic.ai/song/2cejtptzy5hg?sh=kOhNLyPaoXL"
"https://acemusic.ai/song/e2akup8t3i8c?sh=RIRAnxgm4BQ"
"https://acemusic.ai/song/ca77nehisvv2?sh=wVfk3nybJx5"
"https://acemusic.ai/song/5ag3ksskngex?sh=w6TdrFdRJQR"
"https://acemusic.ai/song/w3s99kc9npbs?sh=61SEpyejvVP"
"https://acemusic.ai/song/fkjfwecgdish?sh=bEtP1iK3G1B"


SUNO_UUID_REGEX = re.compile(
    r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
    re.IGNORECASE,
)


ACEMUSIC_ID_REGEX = re.compile(
    r"acemusic\.ai/song/([a-z0-9]{12})(?=[/?#]|$)",
)


if __name__ == "__main__":
    url = "https://acemusic.ai/song/w3s99kc9npbs"
    match = ACEMUSIC_ID_REGEX.search(url)
    print(match.group(1) if match else None)
