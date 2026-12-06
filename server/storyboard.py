"""Validate the storyboard format used for MCP drafts and checked submission."""

import math
import re
import sys


def finite_num(value):
    return (type(value) is int and abs(value) <= sys.float_info.max
            or type(value) is float and math.isfinite(value))


def valid_media_path(path):
    if not isinstance(path, str) or re.search(r'[\\:*?"<>|\x00-\x1f]', path):
        return False
    return all(part and not part.endswith((".", " "))
               and not re.fullmatch(r"(?i:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])",
                                    part.split(".")[0])
               for part in path.split("/"))


def storyboard_media(edit):
    """Return the required files, or raise a readable error before any write."""
    if not isinstance(edit, dict):
        raise ValueError("请先保存完整分镜资料")
    if not isinstance(edit.get("title"), str) or not edit["title"].strip():
        raise ValueError("分镜缺少标题")
    duration = edit.get("D")
    if not finite_num(duration) or duration <= 0:
        raise ValueError("视频总时长 D 必须是正数")
    ratio = edit.get("ratio")
    if not isinstance(ratio, str) or not re.fullmatch(r"[1-9][0-9]{0,5}:[1-9][0-9]{0,5}", ratio):
        raise ValueError("请提供有效的视频比例，如 16:9")
    video = edit.get("video")
    if not valid_media_path(video) or not video.lower().endswith((".mp4", ".webm")):
        raise ValueError("请提供 MP4 或 WebM 视频的剪辑内相对路径")

    def point(value):
        return finite_num(value) and 0 <= value <= duration

    def span(start, end):
        return point(start) and point(end) and start < end

    files = [video]
    seen = set()
    spans = []
    shots = edit.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValueError("分镜至少需要一个镜头")
    for index, shot in enumerate(shots, 1):
        if not isinstance(shot, dict):
            raise ValueError(f"第 {index} 镜资料不完整")
        shot_id = shot.get("id")
        if type(shot_id) is not int or shot_id < 1 or shot_id in seen:
            raise ValueError(f"第 {index} 镜需要唯一的正整数编号")
        seen.add(shot_id)
        if not span(shot.get("s"), shot.get("e")):
            raise ValueError(f"第 {index} 镜的起止时间无效或超出视频长度")
        spans.append((shot["s"], shot["e"]))
        if (not all(isinstance(shot.get(key), str) for key in ("title", "form", "sub", "why"))
                or not shot["title"].strip() or not shot["form"].strip()):
            raise ValueError(f"第 {index} 镜缺少标题、形式、字幕或用意")
        frames = shot.get("frames")
        if not isinstance(frames, list):
            raise ValueError(f"第 {index} 镜需要截图列表；没有截图时用空数组")
        for frame in frames:
            if (not isinstance(frame, list) or len(frame) != 3 or not valid_media_path(frame[0])
                    or "/" in frame[0] or not point(frame[1]) or not isinstance(frame[2], str)):
                raise ValueError(f"第 {index} 镜的截图引用无效")
            files.append(f"frames/{frame[0]}.jpg")
    ordered = sorted(spans)
    if any(current[0] < previous[1] for previous, current in zip(ordered, ordered[1:])):
        raise ValueError("镜头时间重叠")

    labels = edit.get("SFX")
    if not isinstance(labels, dict) or any(not isinstance(label, str) for label in labels.values()):
        raise ValueError("请用 SFX 对象填写音效名称；没有音效时用空对象")
    for key in ("cards", "subs", "cuts", "sfx"):
        if not isinstance(edit.get(key), list):
            raise ValueError(f"请提供 {key} 数组；没有内容时用空数组")
    for card in edit["cards"]:
        if not isinstance(card, dict) or not span(card.get("s"), card.get("e")) or not isinstance(card.get("t"), str):
            raise ValueError("卡片时间或文字无效")
    for sub in edit["subs"]:
        if not isinstance(sub, list) or len(sub) != 3 or not span(sub[0], sub[1]) or not isinstance(sub[2], str):
            raise ValueError("字幕时间或文字无效")
    for cut in edit["cuts"]:
        if (not isinstance(cut, dict) or not point(cut.get("t")) or not finite_num(cut.get("d"))
                or cut["d"] <= 0 or cut["t"] + cut["d"] > duration or not isinstance(cut.get("l"), str)):
            raise ValueError("停顿时间或说明无效")
    for sound in edit["sfx"]:
        if (not isinstance(sound, dict) or not point(sound.get("t"))
                or sound.get("k") not in ("card", "tick", "whoosh")):
            raise ValueError("音效点位或编号无效")
    return list(dict.fromkeys(files))
