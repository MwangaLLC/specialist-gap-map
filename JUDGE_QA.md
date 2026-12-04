# Judge Q&A prep

**1. Isn't this just HRSA's projections?**
HRSA models supply and demand nationally and by state. We go to the county level, show *why* each county needs what it needs (its drivers), forecast where patients will come from, name the medical schools to recruit from, and flag towns about to lose their only specialist. Ours is free and reproducible from public data.

**2. How do you know the identifiers matter, and that it isn't just the CDC model agreeing with itself?**
Two tests. First, held-out states: identifiers explain 90%+ of county differences in heart disease, diabetes and COPD. Second, because CDC estimates partly share inputs, we also tested against real Medicare claims. There the identifiers double what age, income and rurality explain about hospital stays (15% → 31%). Real, but partial.

**3. Why does obesity barely show up?**
Its effect runs through high blood pressure and inactivity. Once those are in the model, obesity adds little on its own. We constrained every identifier to only raise disease, so no weight points in a medically wrong direction.

**4. Why is "need" the national average? Isn't that arbitrary?**
It's a transparent, neutral benchmark: what a county would have if it were staffed like the US average per patient. Published targets disagree. For psychiatry they range from 15.4 to 25.9 per 100k. The method lets a hospital plug in its own target.

**5. Why Medicare-enrolled clinicians only?**
It's the only free national list with a clean specialty and a real practice address. We checked it against the national provider registry in Idaho: 13 endocrinologists in Medicare, 22 in the registry. The registry also keeps clinicians who have stopped practicing, so the true number is likely between the two. Psychiatrists who opt out of Medicare are missed most.

**6. Where does future demand come from?**
Mostly from people aging and moving, not from disease rates changing. We tried to forecast next year's disease rates three ways, and nothing beat "same as last year." So we forecast people instead: each county's population is aged forward with its own record of who moves in and out. Tested against real Medicare enrollment (fit 2015–2020, predict 2020–2025), that had 22% less error than the best trend forecast and was closer for 68% of counties. Turning people into patients uses national disease rates by age; that step is derived, not backtested, and the page says so.

**7. What does the five-year view actually show?**
Two forces. Retirements deepen today's gaps: in cardiology, counties under half the cardiologists they need go from 1,274 today to 1,618 if likely retirees are not replaced. Patient growth lands somewhere else: of about 2.6 million more heart-disease and stroke cases by 2029 (someone with both counts twice), 40% are in counties with enough cardiologists today, and 42% in just 100 counties. Growth and today's coverage are almost unrelated (correlation 0.05). Adding growth pushes the count to 1,661.

**8. What is the "double squeeze"?**
Counties with at least 3 cardiologists today, at least 15% more patients by 2029, and at least a third of those cardiologists likely to retire by 2031: 35 counties with 9.2 million adults, led by Clark County, Nevada, Gwinnett County, Georgia, and Polk County, Florida. The page has the same view for every specialty. The growth side is tested; the retirement side is an estimate from graduation year.

**9. How do you pick schools to recruit from?**
Medicare specialists who graduated in 2005 or later. A school's lift is the share of its graduates practicing in a state, divided by that state's share of all graduates, with at least 3 graduates in the state and 15 nationally. Example: University of Washington psychiatry graduates practice in Idaho at 16 times the national rate (6 of 100), and in Wyoming at 25 times (5 of 100). Idaho has 54% of the psychiatrists its depression rates call for.

**10. What did you try that didn't work?**
A lot, and the page lists it. Fast-food restaurants per resident added nothing beyond survey risk factors (diabetes fit 0.901 without it, 0.899 with it). Building permits, total migration and the share of residents aged 55 to 64 made the forecast worse. Medicaid expansion showed no coverage change to forecast from. Twelve more drivers of patient growth (air quality, four industry mixes, job growth, hospital closures, dialysis stations, overdose deaths, veterans) were tested against the change in Medicare patients with any office visit, with whole states held out; none was kept. That target is a general visit count, not a count by condition, so it cannot rule out a driver of one disease.

**11. Why is Wyoming at 10% for endocrinology?**
Only 1 Medicare-enrolled endocrinologist lists a Wyoming practice ZIP first, against a need of about 10. Some may practice there from a second listed address, and patients travel to Colorado or Utah. It's a real signal of scarcity, but state lines overstate it.

**12. Zero specialists in a rural county: is that really a gap?**
Not always. Patients drive to the neighboring county, and the map says "none who bill Medicare." Canyon County, Idaho shows zero Medicare-enrolled endocrinologists; the registry lists one in Nampa who does not appear in the Medicare specialist file.

**13. What would a hospital do with this tomorrow?**
Pick its service area, sort counties by today's shortfall and the five-year view, call the schools whose graduates already choose its state, and watch the towns about to go dark.

**14. What about HIPAA?**
Everything is public and aggregated, with no patient records. The next step, using a hospital's own admissions to calibrate need, is where HIPAA controls come in.

**15. What would you build next?**
Travel-time catchments, licensing-board data with birth year and active status, pharmacy sales to test as an early signal, and calibration against a hospital's own volumes.

**Code and review:** https://github.com/MwangaLLC/specialist-gap-map (reviewed with Prelint on each pull request).
