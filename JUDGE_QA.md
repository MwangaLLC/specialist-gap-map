# Judge Q&A prep

**1. Isn't this just HRSA's projections?**
HRSA models supply and demand nationally and by state. We go to the county level, show *why* each county needs what it needs (its drivers), add a what-if, and add a retirement outlook. Ours is free and reproducible from public data.

**2. How do you know the identifiers matter, and that it isn't just the CDC model agreeing with itself?**
Two tests. First, held-out states: identifiers explain 90%+ of county differences in heart disease, diabetes and COPD. Second, because CDC estimates partly share inputs, we also tested against real Medicare claims. There the identifiers double what age, income and rurality explain about hospital stays (15% → 31%). Real, but partial.

**3. Why does obesity barely show up?**
Its effect runs through high blood pressure and inactivity. Once those are in the model, obesity adds little on its own. We constrained every identifier to only raise disease, so no weight points in a medically wrong direction.

**4. Why is "need" the national average? Isn't that arbitrary?**
It's a transparent, neutral benchmark: what a county would have if it were staffed like the US average per patient. Published targets disagree. For psychiatry they range from 15.4 to 25.9 per 100k. The method lets a hospital plug in its own target.

**5. Why Medicare-enrolled clinicians only?**
It's the only free national list with a clean specialty and a real practice address. NPPES has everyone, but specialty is self-reported and addresses are often billing offices. Downside: clinicians who opt out of Medicare are missed, especially psychiatrists. Next step: cross-check with NPPES.

**6. Can you predict next year?**
We tried three ways and backtested on 2021–2023. Nothing beat "same as last year," because county disease rates barely move and most of the movement is CDC re-estimation. So need is stable, and supply is what changes. That's why the forward view is retirements: each clinician's graduation year gives their approximate age, and the median clinical retirement age is ~65.

**7. Why is Wyoming at 10% for endocrinology?**
Only 2 Medicare-enrolled endocrinologists list a Wyoming practice ZIP first. Some may practice there from a second listed address, and patients travel to Colorado or Utah. It's a real signal of scarcity, but county and state lines overstate it. Travel-time catchments are a next step.

**8. Zero specialists in a rural county: is that really a gap?**
Not always. Patients drive to the neighboring county. That's why we show coverage at the state level too, and list travel-time catchments as the first next step.

**9. What would a hospital do with this tomorrow?**
Pick its service area, sort counties by shortfall and by the 5-year retirement loss, and target recruitment, outreach clinics or telehealth partnerships where both are bad.

**10. What about HIPAA?**
Everything is public and aggregated, with no patient records. The next step, using a hospital's own admissions to calibrate need, is where HIPAA controls come in.

**11. What would you build next?**
Travel-time catchments, an NPPES cross-check, appointment-availability data from partners, demographic aging projections, and calibration against a hospital's own volumes.
