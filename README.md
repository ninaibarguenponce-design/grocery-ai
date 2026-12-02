# Grocery AI

**Waste less food, save more money.** Snap a grocery receipt, and Grocery AI builds an "eat this first" list with USDA use-by dates, suggests recipes for what expires soonest, checks in with one tap, and shows how much money you threw away.

Applied AI Lab capstone · Georgetown McDonough · Kellen Cody, Paige Galiani, Matt Gargano, Nina Ibargüen Ponce, Marcelino Rivera

**Live prototype:** https://claude.ai/artifact/SybYcn9PaUZqjvHXxCjjnn (sign in to Claude and click **Allow** when asked)

---

## The problem

The EPA estimates consumer food waste costs **$728 per person a year, or $2,913 for a household of four** (about $56 a week). People forget what is in the fridge, date labels are confusing, and most food-tracking apps ask for so much typing that people quit within a week or two.

## How it works

| Step | What happens | Who does it |
|---|---|---|
| 1. Scan | Upload a photo of the receipt | Person |
| 2. Read | Turns the photo into items, prices, store and date, and matches each item to a USDA FoodKeeper food | **AI** (Claude Sonnet 5.5) |
| 3. Check | Review the list: fix names, prices and matches; untick non-food. Nothing is saved until confirmed | **Person** |
| 4. Dates | Use-by date = purchase date + the **shorter** end of the USDA FoodKeeper range for that storage place | Software (USDA data) |
| 5. Eat this first | Items sorted by days left, colored red (0–2), amber (3–5), green (6+), each with a food emoji (tap it for a fun fact) | Software |
| 6. Reminders | "Coming up" card for food with 3–5 days left, and a banner when something needs eating within 2 days | Software |
| 7. Daily check-in | Two quick screens for food within 2 days of its date: **What did you eat?** (all of it, or some left) then **What did you toss?** | Person, a few taps |
| 8. Recipes | 3 quick meals built around what expires first, within the diet profile | **AI** (Claude Haiku 5.5) |
| 9. Waste tracker | Tossed food adds its receipt price to "money wasted, last 30 days" (half the price if some was eaten first) | Software |

**AI never guesses how long food lasts.** Dates come from the USDA table or from the package. When FoodKeeper has no time for a food (e.g. milk, orange juice), the app suggests a date 7 days out, marks it, and asks the user to check the package. Package dates must be realistic (up to a month before or 2 years after purchase), so a typo can't create a date years away.

**Safety checks in software:** food past its date is never sent to the recipe step. Recipes that use an item not in the fridge, or break the diet profile (e.g. meat for a vegetarian), are flagged before cooking.

**Demo mode** (Settings) shows +1 day / +3 days buttons so a presenter can fast-forward to the check-in. Turning it off returns the app to today's date.

## Testing (golden set)

`samples/` holds three made-up receipts with answer keys:

| Receipt | Difficulty |
|---|---|
| A · Harvest Lane | typical |
| B · Capitol Fresh | heavy abbreviations, non-food items, club-savings lines |
| C · Riverside | hard: tilted, blurry, faded, a voided item and a coupon |

Each AI read of a sample is scored automatically against its answer key (items found, correct USDA match, wrong items added, time) and saved under **Settings › Test log**.

**Results (live app, Dec 1, 2026):**

| Receipt | Food items found | Correct USDA match | Wrong items added | Time |
|---|---|---|---|---|
| A | 12/12 | 12/12 | 0 | 6 s |
| B | 10/10 | 10/10 | 0 | 7 s |
| C (hard) | 9/9 | 9/9 | 0 | 6 s |

The same session tested check-ins, a vegetarian profile (3/3 recipes left out the chicken in the fridge) and the waste total. It found two bugs, both now fixed and covered by the automated test: a mistyped package date was accepted (it showed "past date by 739,247 days"), and past-date food was offered to the recipe step.

`tests/test_flow.py` runs the whole flow in a headless browser with a stubbed AI (scan → review → fridge → skip ahead → two-step check-in → recipes → waste) and checks 8 rules, including the two fixes above. Screenshots go to `tests/screens/`.

## Data

- **USDA FSIS FoodKeeper** (public domain): storage times for 613 foods in the fridge, pantry and freezer → `data/foodkeeper_compact.json` as `[name, category, fridge[min,max], pantry[min,max], freezer[min,max]]` in days. Loaded from a public copy of the FSIS JSON (2018 version); the current data.gov release (Jan 2025) should be spot-checked.
- **Synthetic receipts** in `samples/`: fictional stores, names and card numbers, each marked "SAMPLE RECEIPT – TESTING ONLY". No real personal, client or employer data is used.

## Privacy

Receipt photos are sent to Claude only to be read and are never stored. The prompt tells the model to ignore card numbers, member IDs and names. Items, diet settings and check-ins stay in the browser (local storage), with no accounts. Recipe requests send only item names and diet tags. Settings › Delete all my data clears everything.

## Repo layout

```
app/grocery-ai.html       the built, self-contained app (published as a Claude artifact)
src/app_template.html     app source (HTML/CSS/JS)
src/build.py              embeds the FoodKeeper table and sample receipts → app/grocery-ai.html
src/make_receipts.py      generates the synthetic receipts and answer keys
data/                     USDA FoodKeeper table
samples/                  test receipts (PNG + JPG) and answer_keys.json
tests/test_flow.py        end-to-end test with a stubbed AI
```

Rebuild: `python src/build.py` · regenerate receipts: `python src/make_receipts.py samples` · test: `pip install playwright && python tests/test_flow.py`

## Changes since the proposal

- **Hosting:** runs as a Claude artifact instead of Vercel, so there is no API key to manage. The AI calls run through the viewer's own Claude account. Opened outside Claude, the AI steps are disabled but the flow can be shown with **Fill from answer key**.
- **Check-ins:** only food close to its date is asked about, in two quick screens, instead of a daily check on every item (faculty feedback: less upkeep, less alert fatigue).
- **Storage place:** the user confirms fridge, pantry or freezer at review, since shelf life depends on it.
- **Testing built in:** automatic scoring against answer keys.

## Limitations (V1)

No store price comparison, barcode scanning, nutrition tracking, household sync or native app. Dates are guidance, not a food-safety guarantee, and recipes are not guaranteed allergen-free: the user checks ingredients.
