"""End-to-end test of Grocery AI with a stubbed AI (no Claude account needed).

Runs the whole flow in a headless browser and checks the rules that must never break:
scan -> review -> fridge -> skip ahead -> two-step check-in -> recipes -> waste -> settings.
Screenshots of each screen go to tests/screens/.

    pip install playwright && python tests/test_flow.py
"""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "tests/screens"

# Stands in for Claude: a fixed receipt read and fixed recipes. Recipe 1 deliberately lists
# every id it was offered, so the test can check that past-date food is never offered.
STUB = r"""
window.__offered = [];
window.claude = { use: async (n) => {
  if (n !== 'sample') return null;
  return async (input, opts = {}) => {
    await new Promise(r => setTimeout(r, 150));
    if (opts.images) {
      const items = [
        {line:"ORG BABY SPINACH 5OZ",name:"Organic baby spinach",price:2.99,is_food:true,foodkeeper_id:367,storage:"fridge",match_confidence:"high"},
        {line:"GREEK YOGURT PLAIN 32OZ",name:"Plain Greek yogurt",price:5.49,is_food:true,foodkeeper_id:28,storage:"fridge",match_confidence:"high"},
        {line:"BROCCOLI CROWNS",name:"Broccoli crowns",price:2.49,is_food:true,foodkeeper_id:244,storage:"fridge",match_confidence:"high"},
        {line:"WHOLE MILK 1/2 GAL",name:"Whole milk",price:2.89,is_food:true,foodkeeper_id:24,storage:"fridge",match_confidence:"high"},
        {line:"STRAWBERRIES 1LB",name:"Strawberries",price:3.99,is_food:true,foodkeeper_id:429,storage:"fridge",match_confidence:"low"},
        {line:"PPR TWL 6RL",name:"Paper towels",price:8.99,is_food:false,exclude_reason:"non-food"}];
      return {text: JSON.stringify({store:"HARVEST LANE MARKET", purchase_date:"2026-11-28", items}), truncated:false, modelApplied: opts.model};
    }
    const ids = [...String(input).matchAll(/^(\d+)\|/gm)].map(m => +m[1]);
    window.__offered = ids;
    const txt = JSON.stringify([
      {title:"Spinach scramble", minutes:15, uses:ids, pantry_staples:["olive oil"], steps:["Wilt the spinach","Add eggs"], why:"test"},
      {title:"Yogurt bowl", minutes:5, uses:ids.slice(0,1), pantry_staples:[], steps:["Mix"], why:"test"},
      {title:"Broccoli pasta", minutes:20, uses:ids.slice(0,2), pantry_staples:["pasta"], steps:["Boil"], why:"test"}]);
    opts.onText && opts.onText({text: txt, delta: txt});
    return {text: txt, truncated:false, modelApplied: opts.model};
  };
}};
"""

results = []
def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail else ""))

async def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    html = (ROOT / "app/grocery-ai.html").read_text()
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 430, "height": 900})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.set_content("<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
                             "<script>" + STUB + "</script></head><body>" + html + "</body></html>")
        await pg.wait_for_timeout(500)
        shot = lambda n: pg.screenshot(path=str(SHOTS / f"{n}.png"), full_page=True)
        main_text = lambda: pg.inner_text("main")
        await shot("s1_empty")

        # scan + review
        await pg.click("role=tab[name=/Scan/]")
        await pg.click("button.sample >> nth=0")
        await pg.click("text=Read receipt with AI")
        await pg.wait_for_selector("h2:has-text(\"Check the list\")")
        t = await main_text()
        check("non-food line is unticked", "skipped (non-food)" in t.lower())
        await shot("s2_review")

        # an impossible package date is blocked
        d = pg.locator("input[type=date]").first
        await d.evaluate("el => { el.value = '0002-12-08'; el.dispatchEvent(new Event('change', {bubbles: true})); }")
        await pg.wait_for_timeout(150)
        await pg.click("text=/Add \\d+ items/")
        await pg.wait_for_timeout(150)
        check("impossible package date is blocked", "Check the package date" in await pg.inner_text("#toast"))
        d = pg.locator("input[type=date]").first
        await d.evaluate("el => { el.value = '2026-12-20'; el.dispatchEvent(new Event('change', {bubbles: true})); }")
        await pg.wait_for_timeout(150)
        await pg.click("text=/Add \\d+ items/")
        await pg.wait_for_timeout(400)
        check("5 food items added", "Added 5 items" in await pg.inner_text("#toast"))

        # skip ahead: strawberries (2-3 days) go past date, spinach/broccoli (3-5) are due
        await pg.click("text=+3 days"); await pg.wait_for_timeout(200)
        await pg.click("text=+1 day"); await pg.wait_for_timeout(300)
        t = await main_text()
        check("daily check-in appears", "What did you eat?" in t)
        await shot("s3_fridge")

        # two-step check-in: eat the spinach, toss the strawberries
        await pg.click("[data-ci] >> text=Organic baby spinach")
        await pg.click("#checkin >> text=Next")
        await pg.click("[data-ci] >> text=Strawberries")
        await pg.click("#checkin >> text=Done")
        await pg.wait_for_timeout(800)
        toast = await pg.inner_text("#toast")
        check("check-in records eaten and tossed", "1 eaten" in toast and "1 tossed" in toast, toast)

        # recipes never get past-date food
        await pg.click("role=tab[name=/Recipes/]")
        await pg.click("text=Suggest 3 recipes"); await pg.wait_for_timeout(600)
        offered = await pg.evaluate("window.__offered.map(i => ({name: S.items[i].name, left: Math.round((new Date(S.items[i].expires) - new Date(S.today)) / 864e5)}))")
        check("recipes only get in-date food", offered and all(o["left"] >= 0 for o in offered), ", ".join(f"{o['name']} {o['left']}d" for o in offered))
        await shot("s4_recipes")

        # waste total = the tossed strawberries
        await pg.click("role=tab[name=/Waste/]"); await pg.wait_for_timeout(300)
        check("waste total matches tossed item", "$3.99" in await main_text())
        await shot("s5_waste")

        await pg.click("role=tab[name=/Settings/]"); await pg.wait_for_timeout(300)
        await shot("s6_settings")
        check("no page errors", not errors, "; ".join(errors))
        await b.close()
    print(f"\n{sum(results)}/{len(results)} checks passed")
    return all(results)

if __name__ == "__main__":
    raise SystemExit(0 if asyncio.run(main()) else 1)
