"""Rebuild SVG geometry and labels from the source diagrams.

Requires Python packages opencv-python, numpy and rapidocr-onnxruntime.
All output is vector paths and text. Source word positions come from data.js.
"""
import argparse
import json
import re
import tempfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path(tempfile.gettempdir()) / "cet6-vector-ocr"
PALETTE = [
    ("#27accd", 78, 106, 70),
    ("#5256a7", 106, 155, 70),
    ("#69b96e", 35, 78, 65),
    ("#eab860", 0, 26, 25),
]


def read_image(path):
    return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)


def trace_mask(mask, minimum_area=9):
    contours, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    paths = []
    if hierarchy is None:
        return paths
    for index, contour in enumerate(contours):
        if hierarchy[0][index][3] != -1 or cv2.contourArea(contour) < minimum_area:
            continue
        pieces = []
        candidate = index
        while candidate >= 0:
            component = contours[candidate]
            # Tiny holes are compression noise or the original printed letters.
            if candidate == index or cv2.contourArea(component) > 90:
                points = cv2.approxPolyDP(component, 0.6, True).reshape(-1, 2)
                if len(points) > 2:
                    pieces.append("M" + "L".join(f"{x},{y}" for x, y in points) + "Z")
            candidate = hierarchy[0][candidate][2] if candidate == index else hierarchy[0][candidate][0]
        if pieces:
            paths.append("".join(pieces))
    return paths


def detect_center(hsv):
    mask = cv2.inRange(hsv, (106, 90, 50), (150, 255, 255))
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    candidates = [list(map(int, row)) for row in stats[1:] if row[4] > 1200 and row[2] > 65 and row[3] > 30]
    return max(candidates, key=lambda row: row[4]) if candidates else None


def ocr_labels(image, group_id):
    from rapidocr_onnxruntime import RapidOCR
    if not hasattr(ocr_labels, "reader"):
        ocr_labels.reader = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1, det_limit_side_len=1600)
    cache_path = CACHE / f"{group_id:03}.json"
    if cache_path.exists():
        return json.loads(cache_path.read_text("utf8"))
    result, _ = ocr_labels.reader(image, use_cls=False)
    labels = []
    for box, text, score in result or []:
        if not re.search(r"[\u4e00-\u9fff]", text):
            continue
        points = np.asarray(box)
        left, top = points.min(axis=0)
        right, bottom = points.max(axis=0)
        labels.append({"text": text, "box": [float(left), float(top), float(right), float(bottom)], "score": float(score)})
    cache_path.write_text(json.dumps(labels, ensure_ascii=False), "utf8")
    return labels


def verified_branches(group, word_regions, center):
    """Connections transcribed directly from the source diagrams."""
    if group["id"] not in {1, 18}:
        return None
    green, cyan, orange = "#69b96e", "#27accd", "#eab860"
    if group["id"] == 1:
        branches = [
            ("@", "ambition", green), ("ambition", "ambitious", green),
            ("@", "aggressive", cyan), ("aggressive", "aggression", cyan),
            ("aggressive", "congress", cyan),
            ("congress", "congressional", cyan), ("congress", "parliament", cyan),
            ("congress", "ambassador", cyan), ("parliament", "parliamentary", cyan),
            ("@", "conquer", orange), ("conquer", "conquest", orange),
            ("conquest", "conqueror", orange),
        ]
    else:
        branches = []
        for word in ["diagnose", "clinic", "chronic", "benign"]:
            branches.append(("@", word, green))
        for word in ["wholesome", "fatal", "severe", "terminal", "perish"]:
            branches.append(("@", word, orange))
        for word in ["remedy", "salvation", "surgery", "medication", "rescue"]:
            branches.append(("@", word, cyan))
        for source, target in [
            ("diagnose", "diagnosis"), ("clinic", "clinical"),
            ("chronic", "chronically"), ("chronic", "chronicle"),
            ("benign", "malicious"), ("benign", "malignant"), ("malicious", "malice"),
        ]:
            branches.append((source, target, green))
        for source, target in [
            ("wholesome", "contagious"), ("contagious", "acute"),
            ("fatal", "fatality"), ("severe", "severity"), ("terminal", "terminate"),
            ("perish", "destroy"), ("perish", "devastate"),
            ("destroy", "destruction"), ("destroy", "destructive"),
            ("devastate", "devastating"), ("devastate", "devastation"),
        ]:
            branches.append((source, target, orange))
        for source, target in [
            ("remedy", "remedial"), ("remedy", "therapy"),
            ("therapy", "therapist"), ("therapy", "therapeutical"),
            ("salvation", "physician"), ("surgery", "surgical"),
            ("surgical", "surgeon"), ("medication", "tablet"), ("tablet", "portable"),
            ("rescue", "obscure"), ("obscure", "obscurity"), ("obscure", "vague"),
            ("obscure", "secure"), ("secure", "security"), ("secure", "consecutive"),
        ]:
            branches.append((source, target, cyan))
    boxes = {word["word"]: region for word, region in zip(group["words"], word_regions)}
    cx, cy, cw, ch, _ = center
    boxes["@"] = (cx, cy, cw, ch)
    paths = []
    for source, target, color in branches:
        ax, ay, aw, ah = boxes[source]
        bx, by, bw, bh = boxes[target]
        direction = 1 if bx+bw/2 >= ax+aw/2 else -1
        sx = ax+aw/2 if source == "@" else ax+aw if direction > 0 else ax
        sy = ay+ah/2
        tx = bx if direction > 0 else bx+bw
        ty = by+bh/2
        control = (tx-sx)*.55
        radius = 1.7 if source == "@" else .8
        length = max(1, ((tx-sx)**2+(ty-sy)**2)**.5)
        offset_x, offset_y = -(ty-sy)/length*radius, (tx-sx)/length*radius
        coords = [sx-offset_x, sy-offset_y,
                  sx+control-offset_x, sy-offset_y,
                  tx-control-offset_x, ty-offset_y, tx-offset_x, ty-offset_y,
                  tx+offset_x, ty+offset_y,
                  tx-control+offset_x, ty+offset_y,
                  sx+control+offset_x, sy+offset_y, sx+offset_x, sy+offset_y]
        v = [round(value, 2) for value in coords]
        d = f"M{v[0]},{v[1]}C{v[2]},{v[3]} {v[4]},{v[5]} {v[6]},{v[7]}L{v[8]},{v[9]}C{v[10]},{v[11]} {v[12]},{v[13]} {v[14]},{v[15]}Z"
        paths.append({"fill": color, "d": d})
    return paths


def rebuild(group):
    image = read_image(ROOT / group["image"])
    height, width = image.shape[:2]
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    center = detect_center(hsv) if group["id"] < 154 else None
    recognized = ocr_labels(image, group["id"])
    clear_regions = [item["box"] for item in recognized]
    word_regions = []
    for word in group["words"]:
        x, y = word["x"] * width / 100, word["y"] * height / 100
        w, h = word["w"] * width / 100, word["h"] * height / 100
        word_regions.append((x, y, w, h))
    word_colors = []
    for x, y, w, h in word_regions:
        patch = hsv[max(0, int(y)-7):min(height, int(y+h)+8),
                    max(0, int(x)-8):min(width, int(x+w)+8)]
        counts = [np.count_nonzero(cv2.inRange(patch, (low, sat, 50), (high-1, 255, 255))) for _, low, high, sat in PALETTE]
        word_colors.append(PALETTE[int(np.argmax(counts))][0])
    paths = []
    for fill, low, high, saturation in PALETTE:
        mask = cv2.inRange(hsv, (low, saturation, 50), (high - 1, 255, 255))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((2, 2), np.uint8))
        if group["id"] >= 154:
            # The scan's watermark covers these incomplete diagrams.
            # Recreate their readable word boxes without tracing watermark letters.
            mask[:] = 0
        horizontal_lines = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((1, 9), np.uint8))
        for left, top, right, bottom in clear_regions:
            cv2.rectangle(mask, (max(0, round(left)-5), max(0, round(top)-5)),
                          (min(width, round(right)+5), min(height, round(bottom)+5)), 0, -1)
        mask = cv2.bitwise_or(mask, horizontal_lines)
        if center:
            x, y, w, h, _ = center
            cv2.rectangle(mask, (x-2, y-2), (x+w+2, y+h+2), 0, -1)
        if fill == "#eab860":
            count, components, stats, _ = cv2.connectedComponentsWithStats(mask)
            for index, (_, _, component_width, component_height, area) in enumerate(stats[1:], 1):
                if component_width < 40 and 4 <= component_height < 30 and area < 350:
                    mask[components == index] = 0
        if center:
            cx, cy, cw, ch, _ = center
            ring = np.zeros_like(mask)
            cv2.rectangle(ring, (max(0, cx-4), max(0, cy-4)),
                          (min(width-1, cx+cw+4), min(height-1, cy+ch+4)), 255, 3)
            ring = cv2.bitwise_and(ring, mask)
            count, components, stats, centroids = cv2.connectedComponentsWithStats(ring)
            for index in range(1, count):
                if stats[index, 4] < 6:
                    continue
                px, py = centroids[index]
                thickness = min(7, max(2, round(stats[index, 4]/max(stats[index, 2], stats[index, 3]))))
                cv2.line(mask, (round(px), round(py)), (round(cx+cw/2), round(cy+ch/2)), 255, thickness)
        # Give original one-pixel connectors a nonzero area for contour tracing.
        mask = cv2.dilate(mask, np.ones((2, 2), np.uint8))
        paths.extend({"fill": fill, "d": path} for path in trace_mask(mask))
    verified = verified_branches(group, word_regions, center)
    if verified is not None:
        paths = verified

    def rounded_rect(x, y, w, h, radius):
        x, y, w, h, r = [round(value, 2) for value in (x, y, w, h, radius)]
        return f"M{x+r},{y}H{x+w-r}Q{x+w},{y} {x+w},{y+r}V{y+h-r}Q{x+w},{y+h} {x+w-r},{y+h}H{x+r}Q{x},{y+h} {x},{y+h-r}V{y+r}Q{x},{y} {x+r},{y}Z"

    for x, y, w, h in word_regions:
        left, top = max(0, int(x)-8), max(0, int(y)-7)
        patch = hsv[top:min(height, int(y+h)+8), left:min(width, int(x+w)+8)]
        counts = [np.count_nonzero(cv2.inRange(patch, (low, sat, 50), (high-1, 255, 255))) for _, low, high, sat in PALETTE]
        color = PALETTE[int(np.argmax(counts))][0]
        pad_x, pad_y = 7.0, 5.0
        for other_x, other_y, other_w, other_h in word_regions:
            if (other_x, other_y, other_w, other_h) == (x, y, w, h):
                continue
            if min(y+h, other_y+other_h) > max(y, other_y):
                gap = max(other_x-(x+w), x-(other_x+other_w))
                if gap >= 0:
                    pad_x = min(pad_x, max(.5, gap/2-1))
            if min(x+w, other_x+other_w) > max(x, other_x):
                gap = max(other_y-(y+h), y-(other_y+other_h))
                if gap >= 0:
                    pad_y = min(pad_y, max(.5, gap/2-1))
        node_left, node_top = x-pad_x, y-pad_y
        node_right, node_bottom = x+w+pad_x, y+h+pad_y
        palette_index = next(index for index, entry in enumerate(PALETTE) if entry[0] == color)
        _, low_hue, high_hue, min_saturation = PALETTE[palette_index]
        original_color = cv2.inRange(hsv, (low_hue, min_saturation, 50), (high_hue-1, 255, 255))
        core_left, core_right = max(0, round(x)), min(width, round(x+w))
        top_rows = [row for row in range(max(0, round(y)-18), max(0, round(y)))
                    if np.count_nonzero(original_color[row, core_left:core_right]) > .65*w]
        bottom_rows = [row for row in range(min(height, round(y+h)), min(height, round(y+h)+19))
                       if np.count_nonzero(original_color[row, core_left:core_right]) > .65*w]
        if top_rows and bottom_rows:
            old_top, old_bottom = min(top_rows), max(bottom_rows)
            column_height = max(1, old_bottom-old_top-4)
            left_columns = [column for column in range(max(0, round(x)-22), max(0, round(x)))
                            if np.count_nonzero(original_color[old_top+2:old_bottom-2, column]) > .45*column_height]
            right_columns = [column for column in range(min(width, round(x+w)), min(width, round(x+w)+23))
                             if np.count_nonzero(original_color[old_top+2:old_bottom-2, column]) > .45*column_height]
            if left_columns and right_columns:
                node_left = min(node_left, min(left_columns)-2)
                node_right = max(node_right, max(right_columns)+2)
                node_top = min(node_top, old_top-2)
                node_bottom = max(node_bottom, old_bottom+2)
        for other_x, other_y, other_w, other_h in word_regions:
            if (other_x, other_y, other_w, other_h) == (x, y, w, h):
                continue
            if min(y+h, other_y+other_h) > max(y, other_y):
                if other_x+other_w/2 > x+w/2:
                    node_right = min(node_right, other_x-1)
                else:
                    node_left = max(node_left, other_x+other_w+1)
            if min(x+w, other_x+other_w) > max(x, other_x):
                middle = (y+h/2+other_y+other_h/2)/2
                if other_y+other_h/2 > y+h/2:
                    node_bottom = min(node_bottom, middle-.5)
                else:
                    node_top = max(node_top, middle+.5)
        node_width, node_height = max(2, node_right-node_left), max(2, node_bottom-node_top)
        paths.append({"fill": color, "d": rounded_rect(node_left, node_top, node_width, node_height, 4)})
        paths.append({"fill": "#ffffff", "d": rounded_rect(node_left+.8, node_top+.8, node_width-1.6, node_height-1.6, 3)})
    labels = []
    if center:
        x, y, w, h, _ = center
        paths.append({"fill": "#5256a7", "d": rounded_rect(x, y, w, h, h/2)})
        x, y, w, h, _ = center
        title = group["title"]
        # Fit the printed topic into the original central cloud.
        chunks = [title] if len(title) <= 8 else [title[:len(title)//2], title[len(title)//2:]]
        size = min(18, (w - 18) / max(len(chunk) for chunk in chunks))
        for index, chunk in enumerate(chunks):
            labels.append({"text": chunk, "x": round(x + w / 2, 2), "y": round(y + h / 2 + (index - (len(chunks)-1)/2) * (size+3) + size*.34, 2), "fontSize": round(size, 2), "fill": "#ffffff", "anchor": "middle"})
    for item in recognized:
        text = item["text"].strip()
        # Only unambiguous short relationship labels are retained.
        if text not in {"扩", "同根", "近义", "反义", "相关", "变", "转", "同义", "形近", "反", "近"}:
            continue
        left, top, right, bottom = item["box"]
        if center:
            x, y, w, h, _ = center
            if x < (left+right)/2 < x+w and y < (top+bottom)/2 < y+h:
                continue
        labels.append({"text": text, "x": round((left+right)/2, 2), "y": round(bottom-1, 2), "fontSize": round(min(14, bottom-top), 2), "fill": "#7e702d", "anchor": "middle"})
    return {"width": width, "height": height, "paths": paths, "labels": labels, "partial": group["id"] >= 154}


def main():
    CACHE.mkdir(exist_ok=True)
    groups = json.loads((ROOT / "data.js").read_text("utf8").split("=", 1)[1].strip().removesuffix(";"))
    maps = {}
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=4) as pool:
        for group, vector in zip(groups, pool.map(rebuild, groups)):
            maps[str(group["id"])] = vector
            print(f"Built {group['id']}", flush=True)
    (ROOT / "vector-data.js").write_text("window.VECTOR_MAPS = " + json.dumps(maps, ensure_ascii=False, separators=(",", ":")) + ";\n", "utf8")


if __name__ == "__main__":
    main()
