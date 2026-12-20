"""Run against a disposable local library. This never connects to the platform."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright, expect

from july import workflow, openings
from july.storage import Studio
from july.studio import Desk


def check(page, url, root):
    page.goto(url)
    page.get_by_role("button",name="制作下一条").click()
    assert "/?job=" in page.url and len(page.url.split("=")[-1])==16
    first=page.url.split("=")[-1]
    page.locator("video").wait_for(timeout=240000)
    expect(page.get_by_text("金星先过完一年？",exact=True).first).to_be_visible()
    page.wait_for_function("document.querySelector('video').readyState >= 1")
    assert page.locator("video").evaluate("(el) => el.duration")>10
    page.screenshot(path="studio-desktop.png",full_page=True)
    page.set_viewport_size({"width":390,"height":844})
    assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
    page.screenshot(path="studio-mobile.png",full_page=True)
    page.locator('input[name="checked"]').check()
    page.get_by_role("button",name="通过并导出").click()
    page.get_by_label("发布后的数字作品号").fill("1234567890123")
    page.get_by_role("button",name="登记作品").click()
    # Synthetic fixture, deliberately weak retention to trigger a strategy change.
    for key,value in (("plays",500),("likes",4),("comments",1),("shares",1),("percent",15)):
        page.locator(f"input[name={key}]").fill(str(value))
    page.get_by_role("button",name="保存并复盘").click()
    expect(page.get_by_text("将结论前置",exact=False)).to_be_visible()
    page.get_by_role("button",name="制作下一条").click()
    page.locator("video").wait_for(timeout=240000)
    second=page.url.split("=")[-1]
    assert second!=first
    read=lambda job,name:json.loads((Path(root)/job/(name+".json")).read_text(encoding="utf8"))
    assert read(first,"writer")["structure"]=="question_first"
    assert read(second,"writer")["structure"]=="answer_first"
    assert read(first,"fact")["world"]["key"]!=read(second,"fact")["world"]["key"]
    assert read(second,"qa")["pass"]
    assert not (Path(root)/second/"delivery").exists()
    page.get_by_role("button",name="打开逐镜审片室").click(timeout=120000)
    page.wait_for_function("document.querySelector('video').readyState >= 1",timeout=120000)
    assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
    page.get_by_role("button",name="标记此处").click()
    page.locator("textarea").fill("检查角色视线")
    with page.expect_download() as download:
        page.locator("#export").click()
    review=json.loads(Path(download.value.path()).read_text(encoding="utf8"))
    assert review["marks"][0]["text"]=="检查角色视线" and "video" not in review
    page.goto(url)
    page.locator(".drop summary").click()
    page.locator('input[name=source]').set_input_files(Path(root)/first/"master.mp4")
    page.locator('input[name=references]').set_input_files(Path(root)/second/"master.mp4")
    page.locator('input[name=rights]').check()
    page.get_by_role("button",name="开始逐镜分析").click(timeout=120000)
    expect(page.locator("#meta")).to_contain_text("1 部参考片",timeout=120000)
    page.locator(".shot").first.click()
    page.set_viewport_size({"width":1400,"height":960})
    page.screenshot(path="studio-room.png",full_page=True)
    page.locator('[data-view="blind"]').click()
    for vote in ("继续看","划走"):
        page.locator("video").evaluate("(el) => {el.muted = true; return el.play()}")
        page.get_by_role("button",name=vote).click(timeout=10000)
    expect(page.locator("#round")).to_contain_text("原版")
    comparison = Path(root)/"comparison.html"
    openings.screening(Path(root)/first/"master.mp4", comparison, alternative=6, cut=1.5)
    page.goto(comparison.resolve().as_uri())
    assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
    for vote in ("继续看", "划走"):
        page.locator("video").evaluate("(el) => {el.muted = true; return el.play()}")
        page.get_by_role("button",name=vote).click(timeout=10000)
    expect(page.locator("h1")).to_have_text("你对开场的选择")
    for vote in ("继续看", "划走"):
        expect(page.locator("#copy")).to_contain_text(vote)
    page.screenshot(path="studio-screening.png",full_page=True)
    page.get_by_text("重新盲看").click()
    expect(page.locator("h1")).to_have_text("第 1 段 / 共 2 段")
    print("Test fixtures only: two rendered films; editorial change question_first -> answer_first")


if __name__=="__main__":
    cfg=workflow.config(json.loads(Path("examples/observatory.json").read_text(encoding="utf8")))
    with TemporaryDirectory() as root, Desk(root,cfg,0) as desk, sync_playwright() as pw:
        Studio(root).db.close()
        worker=Thread(target=desk.serve_forever,daemon=True)
        worker.start()
        browser=pw.chromium.launch(channel="chrome",headless=True)
        try:
            page=browser.new_page(viewport={"width":1440,"height":960})
            check(page,"http://"+desk.host,root)
        finally:
            browser.close()
            desk.shutdown()
            worker.join()
