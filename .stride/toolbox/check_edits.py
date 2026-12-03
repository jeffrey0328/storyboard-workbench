"""Edit management checks: create, rename, pin, archive and restore on a throwaway data folder.

Usage: python .stride/toolbox/check_edits.py <create|organize|archive>
Needs only the server; content is uploaded through the API, no sample footage or node.
"""
import os
import re
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import ROOT, auth, fail, get, with_server
from check_auth import (err, expect, jbody, req, use)
from check_comments import accounts, post_comment

TODAY = time.strftime("%Y-%m-%d")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def days_ago(n):
    return time.strftime("%Y-%m-%d", time.localtime(time.time() - n * 86400))


def sbw(srv, *args):
    env = dict(os.environ)
    env["SBW_TOKEN"] = srv.token
    return subprocess.run([sys.executable, os.path.join(ROOT, "tools", "sbw.py"),
                           "--server", srv.url, *args],
                          cwd=ROOT, env=env, capture_output=True)


def out_text(r):
    return r.stdout.decode("utf-8", "replace")


def err_text(r):
    return r.stderr.decode("utf-8", "replace")


def list_body(srv, headers, query=""):
    st, h, b = req("GET", srv.url + "/api/edits" + query, headers=headers)
    expect(st == 200, "could not list edits")
    return (jbody(b) or {}).get("edits", [])


def list_ids(srv, headers, query=""):
    return [e["id"] for e in list_body(srv, headers, query)]


def get_edit(srv, headers, edit_id):
    st, h, b = req("GET", srv.url + "/api/edits/%s" % edit_id, headers=headers)
    return st, jbody(b)


def make_edit(srv, headers, edit_id, title, updated=None):
    payload = {"title": title, "edit": {"title": title, "D": 12.0, "shots": []}}
    if updated:
        payload["created"] = updated
        payload["updated"] = updated
    st, h, b = req("PUT", srv.url + "/api/edits/%s/data" % edit_id, payload, headers=headers)
    expect(st == 200, "could not create edit " + edit_id)


def create_edit(srv, headers, title):
    return req("POST", srv.url + "/api/edits", {"title": title}, headers=headers)


def patch_edit(srv, headers, edit_id, payload):
    return req("PATCH", srv.url + "/api/edits/%s" % edit_id, payload, headers=headers)


def restore_edit(srv, headers, edit_id):
    return req("POST", srv.url + "/api/edits/%s/restore" % edit_id, {}, headers=headers)


def put_media(srv, headers, edit_id, rel, blob):
    return req("PUT", srv.url + "/api/edits/%s/media/%s" % (edit_id, rel),
               raw=blob, headers={**headers, "Content-Type": "application/octet-stream"})


def check_create(srv, data):
    owner_cookie, invited_cookie = accounts(srv, data)
    before = list_ids(srv, use(owner_cookie))

    st, h, b = create_edit(srv, use(owner_cookie), "  新片的名字  ")
    expect(st == 200, "owner could not create an edit with a name only")
    body = jbody(b) or {}
    eid = body.get("id") or ""
    expect(bool(ID_RE.match(eid)), "new edit id is not a legal id: %r" % eid)
    expect(body.get("title") == "新片的名字", "name was not stripped: %r" % body.get("title"))
    expect(body.get("status") == "规划中", "new edit is not 规划中: %r" % body.get("status"))
    expect(body.get("created") == TODAY and body.get("updated") == TODAY,
           "new edit dates are not today: %r" % body)
    expect(body.get("edit") is None, "a name-only edit must have no content yet")
    entries = list_body(srv, use(owner_cookie))
    expect([e["id"] for e in entries].count(eid) == 1, "new edit missing from the list")
    entry = next(e for e in entries if e["id"] == eid)
    expect(entry.get("duration") is None and entry.get("shot_count") == 0,
           "empty edit must list duration null and shot_count 0: %r" % entry)

    for bad in ({}, {"title": ""}, {"title": "   "}):
        st, h, b = req("POST", srv.url + "/api/edits", bad, headers=use(owner_cookie))
        expect(st == 400 and "请填剪辑名字" in err(b),
               "empty name %r was not rejected with the Chinese message" % bad)
    expect(len(list_ids(srv, use(owner_cookie))) == len(before) + 1,
           "rejected creates still added list entries")

    st, h, b = create_edit(srv, use(invited_cookie), "受邀新建")
    expect(st == 403, "invited user could create an edit")
    st, h, b = create_edit(srv, None, "匿名新建")
    expect(st == 401, "anonymous create was not 401")
    st, h, b = create_edit(srv, auth(srv), "Agent 接口新建")
    expect(st == 200, "agent could not create an edit through the API")

    r = sbw(srv, "new", "--title", "命令新建的片子")
    expect(r.returncode == 0, "sbw new failed: " + err_text(r)[-300:])
    cmd_id = out_text(r).strip()
    expect(bool(ID_RE.match(cmd_id)) and "\n" not in cmd_id,
           "sbw new must print the new id on one line, got %r" % out_text(r))
    st, body = get_edit(srv, auth(srv), cmd_id)
    expect(st == 200 and body.get("title") == "命令新建的片子"
           and body.get("status") == "规划中",
           "command-created edit missing or wrong: %r" % body)
    r = sbw(srv, "new", "--title", "   ")
    expect(r.returncode != 0 and "请填剪辑名字" in err_text(r),
           "sbw new with a blank name was not rejected: " + err_text(r)[-300:])

    edit = {"title": "命令新建的片子", "D": 3.5,
            "shots": [{"start": 0, "end": 3.5, "frames": ["shot1"]}]}
    st, h, b = req("PUT", srv.url + "/api/edits/%s/data" % cmd_id, {"edit": edit},
                   headers=auth(srv))
    expect(st == 200, "agent could not fill the command-created edit with data")
    video = b"0123456789" * 20
    st, h, b = put_media(srv, auth(srv), cmd_id, "final.mp4", video)
    expect(st == 200, "agent could not upload the video to the new edit")
    st, h, b = put_media(srv, auth(srv), cmd_id, "frames/shot1.jpg", b"fakejpg")
    expect(st == 200, "agent could not upload the frame to the new edit")
    st, h, b = get(srv.url + "/media/%s/final.mp4" % cmd_id, auth(srv))
    expect(st == 200 and b == video, "uploaded video does not read back intact")
    st, body = get_edit(srv, use(owner_cookie), cmd_id)
    expect(st == 200 and body.get("edit") == edit, "filled content differs from what was uploaded")
    entry = next(e for e in list_body(srv, use(owner_cookie)) if e["id"] == cmd_id)
    expect(entry.get("duration") == 3.5 and entry.get("shot_count") == 1,
           "list entry did not pick up the filled content: %r" % entry)
    print("PASS create")


def check_organize(srv, data):
    owner_cookie, invited_cookie = accounts(srv, data)
    make_edit(srv, use(owner_cookie), "org-old", "旧片", days_ago(20))
    make_edit(srv, use(owner_cookie), "org-mid", "中片", days_ago(10))
    make_edit(srv, use(owner_cookie), "org-new", "新片", days_ago(2))
    expect(list_ids(srv, use(owner_cookie)) == ["org-new", "org-mid", "org-old"],
           "baseline list is not recent-first: %r" % list_ids(srv, use(owner_cookie)))

    st, h, b = patch_edit(srv, use(owner_cookie), "org-old", {"pinned": True})
    expect(st == 200 and (jbody(b) or {}).get("pinned") is True, "owner could not pin")
    expect(list_ids(srv, use(owner_cookie)) == ["org-old", "org-new", "org-mid"],
           "pinned edit is not first")
    st, h, b = patch_edit(srv, use(owner_cookie), "org-mid", {"pinned": True})
    expect(st == 200, "second pin failed")
    expect(list_ids(srv, use(owner_cookie)) == ["org-mid", "org-old", "org-new"],
           "pinned group is not recent-first")
    st, body = get_edit(srv, use(owner_cookie), "org-old")
    expect(body.get("updated") == days_ago(20), "pinning must not change the updated date")
    st, h, b = patch_edit(srv, use(owner_cookie), "org-old", {"pinned": False})
    expect(st == 200 and (jbody(b) or {}).get("pinned") is False, "owner could not unpin")
    expect(list_ids(srv, use(owner_cookie)) == ["org-mid", "org-new", "org-old"],
           "unpinned edit did not leave the pinned group")
    patch_edit(srv, use(owner_cookie), "org-mid", {"pinned": False})
    expect(list_ids(srv, use(owner_cookie)) == ["org-new", "org-mid", "org-old"],
           "after unpinning everything the list is not back to recent-first")
    expect(all(e.get("pinned") is False for e in list_body(srv, use(owner_cookie))),
           "list entries must carry the pinned flag")

    st, h, b = patch_edit(srv, use(owner_cookie), "org-old", {"title": "  改名后的旧片  "})
    expect(st == 200 and (jbody(b) or {}).get("title") == "改名后的旧片",
           "rename failed or name not stripped")
    entry = next(e for e in list_body(srv, use(owner_cookie)) if e["id"] == "org-old")
    expect(entry.get("title") == "改名后的旧片", "list still shows the old name")
    st, body = get_edit(srv, use(owner_cookie), "org-old")
    expect(body.get("title") == "改名后的旧片"
           and (body.get("edit") or {}).get("title") == "改名后的旧片",
           "edit content still shows the old name: %r" % body)
    expect(body.get("updated") == TODAY, "rename must bump the updated date to today")
    expect(list_ids(srv, use(owner_cookie)) == ["org-old", "org-new", "org-mid"],
           "renamed edit did not move to the front by recency")

    st, h, b = create_edit(srv, use(owner_cookie), "空剪辑")
    empty_id = (jbody(b) or {}).get("id")
    st, h, b = patch_edit(srv, use(owner_cookie), empty_id, {"title": "空剪辑改名"})
    expect(st == 200, "renaming a content-less edit failed")
    st, body = get_edit(srv, use(owner_cookie), empty_id)
    expect(body.get("title") == "空剪辑改名" and body.get("edit") is None,
           "content-less rename wrong: %r" % body)

    st, h, b = patch_edit(srv, use(owner_cookie), "org-old", {})
    expect(st == 400 and "没有要改的内容" in err(b), "empty patch was not rejected")
    st, h, b = patch_edit(srv, use(owner_cookie), "org-old", {"whatever": 1})
    expect(st == 400 and "没有要改的内容" in err(b), "unknown-only patch was not rejected")
    st, h, b = patch_edit(srv, use(owner_cookie), "org-old", {"title": "   "})
    expect(st == 400 and "请填剪辑名字" in err(b), "blank rename was not rejected")
    st, h, b = patch_edit(srv, use(owner_cookie), "org-old", {"pinned": 1})
    expect(st == 400 and "参数不合法" in err(b), "non-boolean pinned was accepted")
    st, h, b = patch_edit(srv, use(owner_cookie), "org-old", {"archived": "yes"})
    expect(st == 400 and "参数不合法" in err(b), "non-boolean archived was accepted")
    st, h, b = patch_edit(srv, use(owner_cookie), "no-such-edit", {"title": "x"})
    expect(st == 404 and "找不到这条剪辑" in err(b), "patch on unknown edit was not 404")
    st, h, b = patch_edit(srv, use(owner_cookie), "Bad_ID", {"title": "x"})
    expect(st == 400 and "剪辑编号不合法" in err(b), "illegal edit id was not 400")
    st, h, b = patch_edit(srv, use(invited_cookie), "org-old", {"title": "受邀改名"})
    expect(st == 403, "invited user could rename")
    st, h, b = patch_edit(srv, auth(srv), "org-old", {"title": "Agent 改名"})
    expect(st == 403, "agent could rename")
    st, h, b = patch_edit(srv, None, "org-old", {"title": "匿名改名"})
    expect(st == 401, "anonymous patch was not 401")
    print("PASS organize")


def check_archive(srv, data):
    owner_cookie, invited_cookie = accounts(srv, data)
    make_edit(srv, use(owner_cookie), "arch-edit", "要归档的片子", days_ago(5))
    make_edit(srv, use(owner_cookie), "arch-keep", "留着的片子", days_ago(3))
    video = b"videobytes" * 30
    st, h, b = put_media(srv, use(owner_cookie), "arch-edit", "final.mp4", video)
    expect(st == 200, "could not upload the video for the archive test")
    st, h, b = put_media(srv, use(owner_cookie), "arch-edit", "frames/shot1.jpg", b"fakejpg")
    expect(st == 200, "could not upload the frame for the archive test")
    st, h, b = post_comment(srv, use(invited_cookie), 1, "归档前的意见",
                            send=True, edit_id="arch-edit")
    expect(st == 200, "could not leave a comment before archiving")

    st, h, b = patch_edit(srv, use(owner_cookie), "arch-edit", {"archived": True})
    expect(st == 200 and (jbody(b) or {}).get("archived") is True, "owner could not archive")
    for q in ("", "?archived=1", "?show_archived=1&archived=true"):
        for headers in (use(owner_cookie), use(invited_cookie), auth(srv)):
            ids = list_ids(srv, headers, q)
            expect("arch-edit" not in ids and "arch-keep" in ids,
                   "archived edit visible in list (query %r): %r" % (q, ids))
    st, body = get_edit(srv, use(owner_cookie), "arch-edit")
    expect(st == 200 and body.get("archived") is True
           and (body.get("edit") or {}).get("title") == "要归档的片子",
           "archived edit content not readable intact: %r" % body)
    st, h, b = get(srv.url + "/media/arch-edit/final.mp4", use(owner_cookie))
    expect(st == 200 and b == video, "archiving damaged the video")
    st, h, b = get(srv.url + "/media/arch-edit/frames/shot1.jpg", use(owner_cookie))
    expect(st == 200 and b == b"fakejpg", "archiving damaged the frame")
    st, h, b = req("GET", srv.url + "/api/edits/arch-edit/comments", headers=use(owner_cookie))
    expect(st == 200 and any(c.get("text") == "归档前的意见"
                             for c in (jbody(b) or {}).get("comments", [])),
           "archiving lost the comment")
    for rel in ("edit.json", os.path.join("media", "final.mp4"),
                os.path.join("media", "frames", "shot1.jpg")):
        expect(os.path.isfile(os.path.join(data, "edits", "arch-edit", rel)),
               "archiving deleted the file " + rel)

    r = sbw(srv, "restore", "arch-edit")
    expect(r.returncode == 0 and "arch-edit" in out_text(r),
           "sbw restore failed: " + err_text(r)[-300:])
    entries = list_body(srv, use(owner_cookie))
    expect([e["id"] for e in entries][0] == "arch-edit",
           "restored edit is not back at the front by recency")
    expect(entries[0].get("updated") == TODAY, "restore must bump the updated date to today")
    st, h, b = get(srv.url + "/media/arch-edit/final.mp4", use(owner_cookie))
    expect(st == 200 and b == video, "video lost after restore")
    st, h, b = req("GET", srv.url + "/api/edits/arch-edit/comments", headers=use(owner_cookie))
    expect(st == 200 and any(c.get("text") == "归档前的意见"
                             for c in (jbody(b) or {}).get("comments", [])),
           "comment lost after restore")

    patch_edit(srv, use(owner_cookie), "arch-edit", {"archived": True})
    st, h, b = restore_edit(srv, use(owner_cookie), "arch-edit")
    expect(st == 200 and "arch-edit" in list_ids(srv, use(owner_cookie)),
           "owner API restore failed")
    patch_edit(srv, use(owner_cookie), "arch-edit", {"archived": True})
    st, h, b = restore_edit(srv, auth(srv), "arch-edit")
    expect(st == 200 and "arch-edit" in list_ids(srv, use(owner_cookie)),
           "agent API restore failed")
    patch_edit(srv, use(owner_cookie), "arch-edit", {"archived": True})
    st, h, b = patch_edit(srv, use(owner_cookie), "arch-edit", {"archived": False})
    expect(st == 200 and "arch-edit" in list_ids(srv, use(owner_cookie)),
           "unarchive via patch failed")
    st, h, b = restore_edit(srv, use(owner_cookie), "arch-edit")
    expect(st == 200 and "arch-edit" in list_ids(srv, use(owner_cookie)),
           "restore of a non-archived edit must be a harmless 200")

    st, h, b = restore_edit(srv, use(owner_cookie), "no-such-edit")
    expect(st == 404 and "找不到这条剪辑" in err(b), "restore of unknown edit was not 404")
    st, h, b = restore_edit(srv, use(owner_cookie), "Bad_ID")
    expect(st == 400 and "剪辑编号不合法" in err(b), "illegal id on restore was not 400")
    st, h, b = restore_edit(srv, use(invited_cookie), "arch-edit")
    expect(st == 403, "invited user could restore")
    st, h, b = restore_edit(srv, None, "arch-edit")
    expect(st == 401, "anonymous restore was not 401")
    r = sbw(srv, "restore", "no-such-edit")
    expect(r.returncode != 0, "sbw restore of an unknown edit did not fail")
    print("PASS archive")


def main():
    modes = {"create": check_create, "organize": check_organize, "archive": check_archive}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        fail("usage: check_edits.py <create|organize|archive>")
    with_server(modes[sys.argv[1]])


if __name__ == "__main__":
    main()