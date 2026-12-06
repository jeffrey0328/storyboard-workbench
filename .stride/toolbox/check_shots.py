"""Shot save checks: owner changes a shot's start/end seconds on a throwaway data folder.

Usage: python .stride/toolbox/check_shots.py <save|reject>
Needs only the server; content is uploaded through the API, no sample footage or node.
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import fail, with_server
from check_auth import err, expect, jbody, req, use
from check_comments import accounts
from check_edits import TODAY, days_ago, list_body

EDIT_ID = "shot-edit"
EDIT_TITLE = "改镜头样片"


def base_edit():
    return {
        "title": EDIT_TITLE, "D": 12.0,
        "shots": [
            {"id": 1, "s": 0, "e": 4.0, "form": "全屏口播", "title": "开场",
             "on": "无", "sub": "第一句", "why": "理由一", "frames": [["shot1", 2, "2 秒"]]},
            {"id": 2, "s": 4.5, "e": 8.0, "form": "全屏口播", "title": "中段",
             "on": "叠卡片", "sub": "第二句", "why": "理由二", "frames": [["shot2", 6, "6 秒"]]},
            {"id": 3, "s": 8.5, "e": 12.0, "form": "全屏口播", "title": "收尾",
             "on": "无", "sub": "第三句", "why": "理由三", "frames": [["shot3", 10, "10 秒"]]},
        ],
        "cards": [{"s": 1.2, "e": 3.0, "t": "卡片文字"}],
        "sfx": [{"t": 1.2, "k": "card"}, {"t": 6.0, "k": "whoosh"}],
        "cuts": [{"t": 5.0, "d": 0.4, "l": "停顿"}],
        "subs": [[0.0, 2.0, "第一句"], [4.5, 6.0, "第二句"], [8.5, 11.0, "第三句"]],
    }


def make_shot_edit(srv, cookie, updated=None):
    payload = {"title": EDIT_TITLE, "edit": base_edit()}
    if updated:
        payload["created"] = updated
        payload["updated"] = updated
    st, h, b = req("PUT", srv.url + "/api/edits/%s/data" % EDIT_ID, payload, headers=use(cookie))
    expect(st == 200, "could not create the edit for shot checks")


def put_shot(srv, headers, n, payload, edit_id=EDIT_ID):
    return req("PUT", srv.url + "/api/edits/%s/shots/%s" % (edit_id, n),
               payload, headers=headers)


def read_back(srv, headers, edit_id=EDIT_ID):
    st, h, b = req("GET", srv.url + "/api/edits/%s" % edit_id, headers=headers)
    expect(st == 200, "could not read back the edit")
    return jbody(b) or {}


def check_save(srv, data):
    owner_cookie, invited_cookie = accounts(srv, data)
    make_shot_edit(srv, owner_cookie, updated=days_ago(3))
    before = read_back(srv, use(owner_cookie))
    expect(before.get("updated") == days_ago(3), "baseline updated date is not the old one")

    st, h, b = put_shot(srv, use(owner_cookie), 1, {"s": 5.0, "e": 7.25})
    expect(st == 200, "owner could not save a valid shot change: %d %s" % (st, err(b)))
    body = jbody(b) or {}
    shot = (body.get("edit") or {}).get("shots", [None, {}])[1]
    expect(shot.get("s") == 5.0 and shot.get("e") == 7.25,
           "response does not carry the new start/end: %r" % shot)
    expect(body.get("updated") == TODAY, "save did not bump updated to today: %r" % body.get("updated"))

    after = read_back(srv, use(owner_cookie))
    expect(after.get("edit") == body.get("edit"), "re-read differs from the save response")
    shots = after["edit"]["shots"]
    expect(shots[1].get("s") == 5.0 and shots[1].get("e") == 7.25, "new values not persisted")
    for j in (0, 2):
        expect(shots[j] == before["edit"]["shots"][j], "shot %d changed while editing shot 1" % j)
    old_rest = {k: v for k, v in before["edit"]["shots"][1].items() if k not in ("s", "e")}
    new_rest = {k: v for k, v in shots[1].items() if k not in ("s", "e")}
    expect(new_rest == old_rest, "other fields of the edited shot changed: %r" % new_rest)
    for key in ("cards", "sfx", "cuts", "subs", "D", "title"):
        expect(after["edit"].get(key) == before["edit"].get(key),
               "%s changed while editing a shot" % key)
    expect(after.get("created") == before.get("created"), "save changed the created date")
    expect(after.get("status") == before.get("status"), "save changed the status")
    entry = next(e for e in list_body(srv, use(owner_cookie)) if e["id"] == EDIT_ID)
    expect(entry.get("updated") == TODAY, "list entry did not pick up today's date")
    expect(entry.get("duration") == 12.0 and entry.get("shot_count") == 3,
           "list duration/shot_count changed: %r" % entry)
    with open(os.path.join(data, "edits", EDIT_ID, "edit.json"), encoding="utf-8") as f:
        disk = json.load(f)
    expect(disk == after["edit"], "edit.json on disk differs from what the API reads")

    st, h, b = put_shot(srv, use(owner_cookie), 0, {"s": 0, "e": 4})
    expect(st == 200, "integer seconds were not accepted")
    st, h, b = put_shot(srv, use(owner_cookie), 1, {"s": 4.0, "e": 7.25})
    expect(st == 200, "start touching the previous shot's end was rejected")
    st, h, b = put_shot(srv, use(owner_cookie), 2, {"s": 7.25, "e": 12.0})
    expect(st == 200, "end equal to the video length was rejected")
    final = read_back(srv, use(owner_cookie))
    expect([s["s"] for s in final["edit"]["shots"]] == [0, 4.0, 7.25]
           and [s["e"] for s in final["edit"]["shots"]] == [4, 7.25, 12.0],
           "boundary-touching saves did not land: %r" % final["edit"]["shots"])
    print("PASS save")


def check_reject(srv, data):
    owner_cookie, invited_cookie = accounts(srv, data)
    make_shot_edit(srv, owner_cookie, updated=days_ago(4))
    before = read_back(srv, use(owner_cookie))

    def unchanged(why):
        after = read_back(srv, use(owner_cookie))
        expect(after.get("edit") == before.get("edit"), "%s: content was modified" % why)
        expect(after.get("updated") == days_ago(4), "%s: updated date was bumped" % why)

    cases = [
        (1, {"s": 6.0, "e": 6.0}, "起点必须早于终点"),
        (1, {"s": 7.0, "e": 5.0}, "起点必须早于终点"),
        (1, {"s": 9.0, "e": 12.5}, "终点超出视频长度"),
        (0, {"s": -0.5, "e": 2.0}, "起点不能小于 0"),
        (1, {"s": 3.0, "e": 6.0}, "与镜头 0 重叠"),
        (1, {"s": 7.0, "e": 9.0}, "与镜头 2 重叠"),
    ]
    for n, payload, msg in cases:
        st, h, b = put_shot(srv, use(owner_cookie), n, payload)
        expect(st == 400 and msg in err(b),
               "shot %d %r was not rejected with %r: %d %s" % (n, payload, msg, st, err(b)))
        unchanged("reject %r" % payload)

    for payload in ({"s": 5}, {"e": 6}, {"s": "5", "e": 6}, {"s": True, "e": 6},
                    {"s": float("nan"), "e": 6}, {}):
        st, h, b = put_shot(srv, use(owner_cookie), 1, payload)
        expect(st == 400 and "参数不合法" in err(b),
               "bad body %r was not rejected with 参数不合法: %d %s" % (payload, st, err(b)))
        unchanged("bad body %r" % payload)

    for seg in ("abc", "-1", "1.5"):
        st, h, b = put_shot(srv, use(owner_cookie), seg, {"s": 5, "e": 6})
        expect(st == 400 and "镜头编号不合法" in err(b),
               "shot segment %r was not rejected with 镜头编号不合法: %d %s" % (seg, st, err(b)))
    for seg in ("3", "99"):
        st, h, b = put_shot(srv, use(owner_cookie), seg, {"s": 5, "e": 6})
        expect(st == 404 and "找不到这个镜头" in err(b),
               "out-of-range shot %s was not 404: %d %s" % (seg, st, err(b)))
    unchanged("bad shot number")

    st, h, b = put_shot(srv, use(owner_cookie), 0, {"s": 0, "e": 1}, edit_id="no-such-edit")
    expect(st == 404 and "找不到这条剪辑" in err(b), "unknown edit was not 404")
    st, h, b = put_shot(srv, use(owner_cookie), 0, {"s": 0, "e": 1}, edit_id="Bad_ID")
    expect(st == 400 and "剪辑编号不合法" in err(b), "illegal edit id was not 400")

    st, h, b = req("POST", srv.url + "/api/edits", {"title": "空片"}, headers=use(owner_cookie))
    expect(st == 200, "could not create the name-only edit")
    empty_id = (jbody(b) or {}).get("id")
    st, h, b = put_shot(srv, use(owner_cookie), 0, {"s": 0, "e": 1}, edit_id=empty_id)
    expect(st == 404 and "找不到这个镜头" in err(b), "shot change on a content-less edit was not 404")

    st, h, b = req("PUT", srv.url + "/api/edits/shot-nod/data",
                   {"title": "无长度", "edit": {"title": "无长度", "shots": [{"s": 0, "e": 1}]}},
                   headers=use(owner_cookie))
    expect(st == 200, "could not create the edit without D")
    st, h, b = put_shot(srv, use(owner_cookie), 0, {"s": 0, "e": 1}, edit_id="shot-nod")
    expect(st == 400 and "这条剪辑还没有视频长度" in err(b),
           "edit without D was not rejected with the Chinese message: %d %s" % (st, err(b)))

    st, h, b = put_shot(srv, use(invited_cookie), 1, {"s": 5, "e": 6})
    expect(st == 403 and "没有权限" in err(b), "invited user could change a shot")
    st, h, b = put_shot(srv, {"Authorization": "Bearer invalid-test-token"}, 1, {"s": 5, "e": 6})
    expect(st == 401, "invalid agent token could change a shot")
    st, h, b = put_shot(srv, None, 1, {"s": 5, "e": 6})
    expect(st == 401, "anonymous shot change was not 401")
    unchanged("role rejection")
    print("PASS reject")


def main():
    modes = {"save": check_save, "reject": check_reject}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        fail("usage: check_shots.py <save|reject>")
    with_server(modes[sys.argv[1]])


if __name__ == "__main__":
    main()
