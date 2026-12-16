# Smart Spatio-Temporal Document Retrieval

**Phase 12-A · 13 slides · 7:00 presentation + 3:00 live demo**

Follow one Reuters story, **BAHIA COCOA REVIEW**, from its raw SGML to its final rank. Return to the same story in the demo. The central question is whether a better match for time and place puts the best answers first.

## Presentation guide

- Use the heading after each slide number as its title. Project only the **On screen** material and the specified visual. The Arabic notes, sources, evidence tables marked for discussion and appendix stay with the presenters.
- Use 16:9, a warm off-white canvas `#FAF8F1`, forest green `#164737` for headings and lines, and charcoal `#252F2B` for text. Reserve amber `#C98724` for a marker or underline. Pair emphasis with a label or bold type.
- Set titles at 36–42 pt, body at 24–28 pt and numeric tables at 20–22 pt. Use a plain sans serif with tabular digits. Keep decimals aligned. Avoid stock art, transitions and motion. Use the screenshots at their original aspect ratios.
- The clock below is cumulative. Aim to finish the architecture by 1:25, ranking by 3:51 and the results by 5:52. Keep the final 68 seconds for errors and the transition. All times are rehearsal targets.

## Slide 1 — Smart Spatio-Temporal Document Retrieval

**Time** 0:00–0:12 · 12 s

**On screen**

Information Retrieval · Fall 2026–2027<br>
Instructor · Hamed Abdelhaq<br>
Noor Khwaireh · Omar Obaid

**What · When · Where**

**Visual** — Set the title on two lines, breaking before “Document Retrieval”. Put the course and team below. Space the three question words evenly along a thin green rule.

**Arabic speaker notes**

كيف نلاقي خبر من بين أكثر من واحد وعشرين ألف خبر؟ في مشروعنا بنسأل ثلاثة أسئلة. شو الموضوع؟ متى نُشر الخبر؟ ووين؟

**Sources** — [Course handout, cover and §§1, 7](../IR-Project-Handout_Fall_2026-2027.docx.pdf). English names supplied by the team. No student IDs provided.

## Slide 2 — Which cocoa story should come first?

**Time** 0:12–0:34 · 22 s

**On screen**

| Q1 · What | When | Where |
|---|---|---|
| cocoa harvest | February 1987 | Brazil |

**First with BM25 keyword search** · Cocoa exporters, 8 April · Yaoundé · NEWID 15095<br>
**First with all four signals** · Bahia cocoa review, 26 February · Salvador · NEWID 1

Can we reward the right time and place without losing the topic?

**Visual** — Put the three query fields across the top. Under them, align the two leading results by date and city. Underline “26 February” and “Salvador”. These are short descriptions of the articles.

**Arabic speaker notes**

لو طلبنا أخبار حصاد الكاكاو في البرازيل خلال شباط، البحث بالكلمات رفع خبرًا عن المصدّرين من ياوندي في نيسان. الخبر فيه كلمة كاكاو، لكن الزمان والمكان مختلفان. لما أضفنا المعنى والوقت والمكان، خبر باهيا المنشور في شباط انتقل من المرتبة الثالثة للأولى.

**Sources** — [Handout §5b](../IR-Project-Handout_Fall_2026-2027.docx.pdf), [Q1 tuple](../src/retrieval_evaluation.py), [notebook 08, final hybrid A and D lists](../notebooks/08_search_ranking.ipynb), [final audit](FINAL_AUDIT.md). Reuters records 15095 and 1 supply the dates and datelines.

## Slide 3 — Keeping all 21,578 Reuters articles

**Time** 0:34–1:00 · 26 s

**On screen**

**Reuters-21578, Distribution 1.0** · 22 SGML files · 26 Feb–20 Oct 1987

Latin-1 → Beautiful Soup tolerates malformed SGML → decode entities, remove controls and normalize whitespace

| Missing source tags | Articles |
|---|---:|
| TITLE | 737 |
| BODY | 2,535 |
| DATELINE | 2,535 |

- **1,798 BRIEF** · Keep the headline and leave the body empty.
- **737 UNPROC** · Recover text from 736. Keep the remaining record.
- **21,578 unique NEWIDs** · 0 duplicates · 1,799 empty final bodies

**Visual** — Place the input and cleaning line above two columns for raw counts and recovery. Close with the ID check across the bottom. The missing-tag categories overlap.

**Arabic speaker notes**

الملفات القديمة فيها وسوم ناقصة ومحارف تحكّم. قرأناها بترميزها الأصلي ونظّفنا النص. في الأخبار القصيرة احتفظنا بالعنوان، وفي الأخبار غير المنظّمة استرجعنا النص من ٧٣٦ سجلًا. عشان هيك، عدد النصوص الفارغة بعد التنظيف أقل من عدد وسوم النص المفقودة. حافظنا على رقم كل خبر حتى لو بقي فارغًا.

**Sources** — [Dataset README](../data-project-IR/README.txt), [parser](../src/parser.py), [validation CLI](../scripts/parse_dataset.py), [Phase 03 counts](handoffs/phase-03.md). NEWID 12793 has no usable text. The parser retains the uncertain source date for 15370 and leaves 17192 undated because its hour is invalid.

## Slide 4 — Two pipelines share one Elasticsearch index

**Time** 1:00–1:25 · 25 s

**On screen**

```mermaid
---
config:
  theme: base
  themeVariables:
    primaryColor: "#FAF8F1"
    primaryTextColor: "#252F2B"
    primaryBorderColor: "#164737"
    lineColor: "#164737"
    clusterBkg: "#F0F3EB"
    clusterBorder: "#164737"
  flowchart:
    nodeSpacing: 22
    rankSpacing: 28
---
flowchart LR
  subgraph I["Indexing"]
    direction LR
    A["Reuters<br/>SGML"] --> B["Parse and<br/>clean"]
    B --> C["NLP<br/>Dates and places"]
    B --> D["MiniLM<br/>Title + body"]
    C --> E["Select point<br/>Bulk load"]
    D --> E
  end
  E --> X[("Elasticsearch 8.15.5<br/>reuters21578")]
  subgraph Q["Per query"]
    direction LR
    W["Web client"] --> F["FastAPI"]
    F --> N["Normalize time and place<br/>Encode topic"]
    N --> R["Hybrid<br/>query"]
  end
  R --> X
  X --> H["Ranked hits and scores<br/>FastAPI → Web client"]
  style X fill:#164737,color:#FAF8F1,stroke:#164737
```

**Shared components** · spaCy + dateparser · offline geocoder · same MiniLM encoder

**Visual** — Lay the two paths in horizontal lanes meeting one green index cylinder. Follow the response on the right from the index through FastAPI to the client. Use the diagram labels as printed. Only the ranked search route needs this full query pipeline.

**Arabic speaker notes**

في المسار الأول بنجهّز الأخبار مرة عند بناء الفهرس. نستخرج التواريخ والأماكن، ونحوّل العنوان والنص إلى متجه، وبعدين نخزّنهم مع رقم الخبر. في المسار الثاني، الواجهة ترسل الطلب للخادم. بنستخدم نفس أدوات التحليل ونفس نموذج التمثيل، عشان نقارن السؤال والخبر بطريقة متّسقة. النتائج ترجع مع تفاصيل الدرجات.

**Sources** — [Indexing](../src/indexing.py), [article extraction](../src/extraction.py), [query processing](../src/query_processing.py), [embeddings](../src/embeddings.py), [ranking](../src/search.py), [FastAPI](../src/api.py), [web client](../web/index.html), [Compose](../docker-compose.yml).

## Slide 5 — What did “last year” mean in 1987?

**Time** 1:25–1:57 · 32 s

**On screen**

**NEWID 1 · Published 26 February 1987**<br>
spaCy DATE + phrase patterns → dateparser + calendar rules

| Original words | Stored date or interval | Meaning |
|---|---|---|
| February 28 | 1987-02-28 | Day |
| March | 1987-03 | Month |
| last year | 1986 | Year |
| the week ended February 22 | 1987-02-16 → 1987-02-22 | Inclusive week |
| early January | 1987-01-05 | Approximate |
| late this year | — | Unresolved |

**Visual** — Anchor the table to the publication date. Use a short horizontal bracket under the inclusive week and an amber dot beside “Approximate”. Keep the original words visible for every row.

**Arabic speaker notes**

التاريخ المرجعي هو يوم نشر المقال. مثلًا، السنة الماضية في هذا الخبر تعني ١٩٨٦. وإذا ورد شهر آذار وحده، نخزّن الشهر بدون اختراع يوم. الأسبوع المنتهي في ٢٢ شباط يبدأ يوم ١٦ ويشمل اليومين. بداية كانون الثاني قدّرناها باليوم الخامس وعلّمناها كتقدير. أمّا عبارة أواخر هذه السنة فاحتفظنا بالنص وتركنا القيمة فارغة.

**Sources** — [Temporal rules](../src/temporal.py), [article context](../src/extraction.py), [notebook 02](../notebooks/02_entity_extraction.ipynb), [Phase 04](handoffs/phase-04.md), [Phase 06 corrections](handoffs/phase-06.md). All six rows checked in `reuters21578/_doc/1`, field `temporal_expressions`. Query Q2 uses the last complete Monday–Sunday week of March, 23–29 March 1987.

## Slide 6 — Which place does a name describe?

**Time** 1:57–2:29 · 32 s

**On screen**

spaCy **GPE** · cities and countries  **LOC** · natural features  **FAC** · facilities<br>
Offline GeoNames via PyWorldAtlas → SQLite candidate cache → context and feature type

| Evidence | Resolution |
|---|---|
| SALVADOR + Bahia · NEWID 1 | Salvador, Brazil · 12.976° S, 38.491° W |
| Georgia alone | Unresolved |
| Georgia, United States, Atlanta | US state |
| Georgia, Tbilisi | Country · GE |

**One article point**<br>
Dateline city → most frequent resolved body point → first PLACES country centroid → empty<br>
Record the choice in `geopoint_source`.

**Visual** — Use the four examples as a decision table. Connect the three Georgia rows with a bracket labeled “Context”. Draw the fallback sequence beneath the table in order of priority.

**Arabic speaker notes**

اسم جورجيا وحده ممكن يدل على دولة أو ولاية، فبنتركه بدون إحداثيات. وجود أتلانتا والولايات المتحدة يرجّح الولاية، وتبليسي ترجّح الدولة. بنخزّن الاحتمالات محليًا وبنختار حسب سياق كل خبر. وللترتيب نحتاج نقطة واحدة. نبدأ بمدينة إرسال الخبر، ثم أكثر نقطة تكرارًا في النص، ثم مركز أول بلد في تصنيف رويترز. إذا ما توفّر دليل، تبقى فارغة.

**Sources** — [Entity types](../src/geographic.py), [context and caching](../src/geocoding.py), [point selection](../src/indexing.py), [notebook 02, disambiguation examples](../notebooks/02_entity_extraction.ipynb), [Phase 08, Salvador](handoffs/phase-08.md). Georgia rows are controlled examples. A tie between body points goes to the first occurrence. Editorial labels stay separate from extracted mentions.

## Slide 7 — From cleaned text to a searchable index

**Time** 2:29–3:01 · 32 s

**On screen**

**Content** · strip HTML → standard tokens → lowercase → English stop words out → length ≥ 3 → Porter stemming

```text
_analyze · article_content
Showers continued throughout the week in <b>Bahia</b>
→ [shower, continu, throughout, week, bahia]
```

**Title** · English + exact keyword + edge n-grams (3–15) · cocoa → coc, coco, cocoa<br>
**Strict mapping** · nested authors, time expressions and places · date · geo_point<br>
**MiniLM** · 384-dimensional cosine vector for title + body

**Bulk** · 500–2,000 per batch · NEWID → _id · 21,578 IDs verified · 0 failures

**Visual** — Give the analyzer trace the largest type in a lightly tinted strip. Under it, align the three field descriptions. Add a small lock icon next to the bulk line labeled “Rebuild requires --rebuild, exact name and ownership”.

**Arabic speaker notes**

هون بنشوف نتيجة المحلّل الفعلية. حذف وسم التنسيق وكلمة مثل «the»، واختصر كلمة «continued» لجذرها المستخدم في البحث. للعنوان نخزّن بدايات الكلمات للاقتراحات. الحقول المتداخلة بتحافظ على ارتباط كل اسم بإحداثياته. نرسل الأخبار على دفعات، ونتحقق من الأرقام بعد التحميل. إعادة البناء تحتاج خيارًا صريحًا ونتحقق من اسم الفهرس وملكيته قبل حذفه.

**Sources** — [Strict mapping](../config/index_mapping.json), [analyzer notebook](../notebooks/04_mapping_analyzers.ipynb), [recorded analyzer output](handoffs/phase-05.md), [encoder](../src/embeddings.py), [bulk checks](../src/indexing.py), [Phase 06](handoffs/phase-06.md). The live `_analyze` call reproduced these tokens. The model truncates long inputs at 256 tokens. NEWID 12793 has no vector. Replacing an existing index requires `--rebuild`, the exact concrete project index name and the ownership marker. Failures log IDs and reasons.

## Slide 8 — How four signals become one score

**Time** 3:01–3:51 · 50 s

**On screen**

| Signal | Frozen weight | Score |
|---|---:|---|
| Lexical L | 0.35 | b / (b + 10) |
| Semantic S | 0.35 | (1 + cosine) / 2 |
| Time T | 0.15 | G(days outside interval / 7) |
| Place P | 0.15 | G(distance in km / 500), with country membership |

$$
\mathrm{score}(d,q)=\frac{\sum_{i\in I} w_i s_i(d,q)}{\sum_{i\in I} w_i}
\qquad G(x)=e^{-x^2/2}
$$

**b** = BM25 · title ×3, body ×1 · all-term bonus on<br>
**I** = active signals · Q5 uses 50% time + 50% place<br>
Time and place are soft signals. Eligible country membership scores 1.

```mermaid
---
config:
  theme: base
  themeVariables:
    xyChart:
      backgroundColor: "#FAF8F1"
      titleColor: "#164737"
      plotColorPalette: "#164737"
---
xychart-beta
    title "Gaussian proximity"
    x-axis "Distance in σ" [0, 0.25, 0.50, 0.75, 1, 1.25, 1.50, 1.75, 2, 2.25, 2.50, 2.75, 3]
    y-axis "Score" 0 --> 1
    line [1, 0.9692, 0.8825, 0.7548, 0.6065, 0.4578, 0.3247, 0.2163, 0.1353, 0.0796, 0.0439, 0.0228, 0.0111]
```

**Visual** — Use the left 58% for the four rows and the right 42% for the green curve. Set the equation across the bottom. In the slide rendering label only whole σ ticks and mark the first σ in amber. Label it “7 days or 500 km → 0.607”. Both axes are linear. This is the distance component before applying a country match.

**Arabic speaker notes**

أولًا بنقرّب الدرجات لنفس المقياس، بين صفر وواحد. العنوان إله وزن أكبر من النص، واجتماع الكلمات يعطي مكافأة. المتجهات بتقيس التشابه في المعنى. داخل الفترة درجة الوقت كاملة. بعد سبعة أيام من أقرب طرف بتنزل لحوالي ستين بالمئة. ونفس المنحنى للمسافة عند خمسمئة كيلومتر. إذا تأكدنا أن النقطة داخل البلد المطلوب، تأخذ درجة مكان كاملة. البعد بخفّض الترتيب، لكنه ما بحذف الخبر. بنقسم على مجموع الأوزان المستخدمة، فلو ما في كلمات، الوقت والمكان كل واحد إله النصف.

**Presenter detail** — The extra BM25 clause uses AND for a multiword query alongside the ordinary OR match. The semantic script returns cosine + 1, then its weight is halved. The active set depends on the variant and supplied query fields. A missing document signal contributes zero without changing the denominator. No active signal gives an empty list.

Time uses the **publication day** and the nearest edge of the inclusive query interval. Place uses great-circle distance from the article geopoint. For countries with both a point and a boundary, **P = max(membership, distance score)**. Membership is 1 inside the polygon or within its 0.05° margin with a matching resolved country mention. The margin covers coastal cases such as Salvador. Label-derived centroids cannot earn membership but can receive distance credit. Use the available component alone if only one exists. The team froze the profile after separate T1–T4 observations. Optional manual calibration remained **0/29**.

**Sources** — [Frozen settings](../evaluation/ranking_freeze.json), [search implementation](../src/search.py), [training queries](../src/calibration.py), [notebook 08](../notebooks/08_search_ranking.ipynb), [country correction](handoffs/phase-08.md), [training replay](../notebooks/11_retrieval_evaluation.ipynb).

## Slide 9 — From a typo to a map and a timeline

**Time** 3:51–4:17 · 26 s

**On screen**

- **Suggest** · `co` → 0 · `coc` and `cocao` → 10 each · **BAHIA COCOA REVIEW** first
- **Rank** · Q1 → NEWID 1 · **0.8463** · inspect four scores
- **Map** · Top 10 names · “U.S.” → **7,114 mentions in 3,277 articles**
- **Count by day** · 21,577 dated articles · 237 days · **38** match “crude oil” near the Persian Gulf

**Search rewards proximity. Timeline requires every supplied filter.**

**Visual** — Use the genuine captures below. Put the map and daily histogram side by side, with the first two lines above and the numeric captions immediately below their panels. For projection, frame the map panel and chart area, keeping all axes. Keep the full captures for the demo. The numbers on the map refer to ranks. The Gulf chart spans 26 February–20 October 1987, 0–4 articles per day, including 216 zero-count days.

![Reuters Archive geography showing ranked names, mentions, article counts and mapped points](assets/phase-12/geography.png)

![Reuters Archive timeline showing the crude oil and Persian Gulf filters, 38 articles and their daily counts](assets/phase-12/gulf.png)

**Arabic speaker notes**

من الحرف الثالث بنعرض اقتراحات. حتى مع تبديل آخر حرفين في كلمة كاكاو، ظهر نفس العنوان أولًا. بالخريطة، ممكن يرد اسم البلد عدة مرات في خبر واحد، فعرضنا عدد المرّات وعدد الأخبار. وفي الرسم اليومي، طلبنا أخبار النفط ضمن خمسمئة كيلومتر من الخليج، فوجدنا ٣٨ خبرًا. هنا المسافة شرط فعلي للعدّ.

**Presenter detail** — Exact title prefixes take priority, then `AUTO` fuzziness fills eligible suggestions. Titles are deduplicated. Geography uses nested terms for exact spellings and reverse-nested counts for distinct articles. A dot shows the most frequent resolved point. The daily `date_histogram` includes empty days. The Gulf example combines a lexical match on **either** “crude” or “oil” with a 500 km radius, with time blank. It counts all matching dated articles.

**Sources** — [Autocomplete](../src/autocomplete.py), [analytics](../src/analytics.py), [API](../src/api.py), [client](../web/index.html), [notebook 07](../notebooks/07_title_autocomplete.ipynb), [notebook 09](../notebooks/09_analytics.ipynb), [Phase 10](handoffs/phase-10.md). Screenshots captured from the local Reuters Archive in headless Chromium on Linux during Phase 12-A.

## Slide 10 — How reliable were the extracted places and dates?

**Time** 4:17–4:57 · 40 s

**On screen**

| Task and sample | Precision | Recall | F1 |
|---|---:|---:|---:|
| Countries · 500 random articles · micro | 69.62% | 48.16% | 56.94% |
| Time expressions · 50 selected short articles | 100% | 97.18% | 98.57% |

**Countries** · Resolved title/body codes vs Reuters PLACES<br>
275 matches · 120 extra · 296 missed · Editorial labels describe subjects.

**Expressions** · 69/71 detected · 0 extra · **67/69 normalizable expressions correct (97.10%)**

AI-assisted selection and review with predictions visible. Temporal results apply to this sample only.

**Visual** — Keep the two sample descriptions next to their metrics. Underline country recall. Beneath the table use separate country and time rows. Keep the sample warning in full-size text.

**Arabic speaker notes**

للأماكن اخترنا خمسمئة خبر عشوائيًا. قارنا رموز الدول المستخرجة من العنوان والنص بتصنيفات رويترز. استبعدنا أي نقطة مأخوذة من التصنيف نفسه. المحرّر يحدّد موضوع الخبر، وممكن يتجاهل بلدًا ذُكر عرضًا. للتواريخ اخترنا خمسين خبرًا قصيرًا بتواريخ واضحة. اكتشفنا ٦٩ تعبيرًا، وحوّلنا ٦٧ من التعابير القابلة للتحديد بشكل صحيح. الاختيار والمراجعة كانا بمساعدة الذكاء الاصطناعي والنتائج ظاهرة، فما بنعمّم الدقة على الأرشيف كله.

**Presenter detail** — Geography uses unique ISO country sets per NEWID, seed 42, excluding document geopoints. Detection matches case-sensitive expression text after normalizing whitespace within each article. The two missing phrases had unknown reference values. Two detected intervals stayed unresolved, including “today through June 30” in NEWID 12004. Review included a revision to NEWID 2208 after comparison. Acceptance of this method for the course’s by-hand requirement remains open.

**Sources** — [Country evaluation](../src/geographic_evaluation.py), [temporal evaluation](../src/temporal_evaluation.py), [reviewed expressions](../evaluation/temporal_annotations.csv), [executed notebook 10](../notebooks/10_extraction_evaluation.ipynb), [Phase 11 review update](handoffs/phase-11.md), [final audit](FINAL_AUDIT.md).

## Slide 11 — D leads on graded ranking across 14 comparable queries

**Time** 4:57–5:52 · 55 s

**On screen**

15 held-out queries including Q1–Q5 · Top 20 per variant → 1,160 hits → 573 judged pairs<br>
0 irrelevant · 1 partial · 2 full · Grades 1 and 2 count as relevant

**All 15 queries**

| Variant | P@10 | MAP | nDCG@10 |
|---|---:|---:|---:|
| A | 0.9000 | 0.5014 | 0.5599 |
| B | 0.9333 | 0.5328 | 0.6010 |
| C | 0.9400 | 0.5183 | 0.8579 |
| D | 0.9533 | 0.5364 | 0.8720 |

**Comparable 14**

| Variant | P@10 | MAP | nDCG@10 |
|---|---:|---:|---:|
| A | 0.9643 | 0.5372 | 0.5999 |
| B | 1.0000 | 0.5709 | 0.6439 |
| C | 0.9357 | 0.4839 | 0.8478 |
| D | 0.9500 | 0.5033 | 0.8628 |

Q5 has no text, so A and B return nothing.<br>
A BM25 · B adds semantics · C adds time and place to A · D uses all four<br>
**D vs A, comparable nDCG@10 · +26.29 percentage points · 11 wins, 1 loss, 2 ties**<br>
Team reviewed and approved AI-assisted suggestions. Independent blind grading is unverified.

**Visual** — Place both tables side by side with identical widths. Put the Q5 explanation under the right table. Bold B’s two binary means and D’s graded mean on the right. Put the gain in a green band with a short amber underline. Keep the disclosure visible.

**Arabic speaker notes**

جرّبنا أربع طرق على خمسة عشر سؤالًا، وجمعنا أول عشرين نتيجة من كل طريقة. بعد إزالة التكرار داخل كل سؤال، صار عنا ٥٧٣ زوجًا للتقييم. الدرجة واحد تعني تطابقًا جزئيًا، واثنان تطابقًا كاملًا. الدقة تحسب كم نتيجة مناسبة بين أول عشر. ومتوسط الدقة يراعي ترتيب النتائج المناسبة حتى المرتبة عشرين. المقياس الأخير يكافئ التطابق الكامل أكثر، خصوصًا في البداية. السؤال الخامس بدون كلمات، فاستبعدناه في المقارنة الثانية. تحسّن الترتيب المتدرّج بحوالي ٢٦ نقطة مئوية في النظام الكامل، بينما تفوّق النظام الثاني بالمقياسين الثنائيين. الفريق راجع الاقتراحات المدعومة بالذكاء الاصطناعي واعتمدها، ولا نقدر نؤكّد وجود تقييم مستقل ومعمّى.

**Presenter detail** — 58 nonempty lists × 20 hits. The pool contains 570 distinct NEWIDs and 573 distinct (query, NEWID) pairs. Grades 0/1/2 occur 46/392/135 times. Partial matches account for most binary positives. Q5 contributes zeros for A and B in the all-query mean. The gain is 0.8628 − 0.5999 = 0.2629 on a 0–1 scale, expressed in percentage points.

- **Precision@10** divides the count of grades ≥ 1 in the first ten by ten.
- **Pooled MAP** averages per-query AP. Add precision at each relevant rank through 20 and divide by the number of relevant items anywhere in that query’s judged pool. Relevance beyond the pool is unknown.
- **nDCG@10** sums $(2^{g_r}-1)/\log_2(r+1)$ for ranks 1–10 and divides by the same sum for the best possible order of the pool. A full match earns gain 3, a partial match 1.
- Reviewer numbers identify assignments. Earlier rules used keywords, dates and locations to suggest grades. Approval with those suggestions available can anchor judgments. No independent agreement estimate is available.

**Sources** — [Query tuples, pooling and metrics](../src/retrieval_evaluation.py), [approved judgments](../evaluation/relevance_judgments.csv), [ordered ranking checksum](../evaluation/retrieval_rankings.sha256), [notebook 11](../notebooks/11_retrieval_evaluation.ipynb), [notebook 12](../notebooks/12_error_analysis.ipynb), [audit](FINAL_AUDIT.md). Both tables were recomputed from the local frozen rankings and approved grades and checked against notebook 12.

## Slide 12 — Three cases where proximity outweighed the topic

**Time** 5:52–6:37 · 45 s

**On screen**

| Query | Higher in D · rank / grade / score | Lower in D · rank / grade / score | Decisive contribution |
|---|---|---|---|
| Q1 · Brazil cocoa | Rio coffee 1842 · 5 / 0 / 0.6423 | Indonesian cocoa 275 · 12 / 1 / 0.5853 | Place 0.1500 vs 0.0000 |
| Q8 · Canadian wheat | Manitoba crops 18306 · 3 / 0 / 0.7725 | Wheat Board 1674 · 5 / 1 / 0.6626 | Time 0.1500 vs ≈0 |
| Q15 · Malaysian rubber exports | KL shortage 10615 · 4 / 1 / 0.7630 | Singapore meeting 15424 · 17 / 2 / 0.6644 | Place 0.1765 vs 0.0110 |

**A → D** · P@10 fell by 0.20 on Q1 and Q8. On Q15, P@10 stayed at 1.00 while nDCG@10 fell from 0.6889 to 0.6460.

**Visual** — Stack three pairs. In each result cell put the story and NEWID on one line and the three numbers below. Highlight the last column. “KL” means Kuala Lumpur. Label the numbers as weighted contributions. Use the supporting table below only for discussion.

**Arabic speaker notes**

في البرازيل ارتفع خبر القهوة فوق خبر كاكاو من إندونيسيا لأن نقطة المكان رجّحت كفّته. وفي كندا، خبر أمطار حزيران يتكلم عن محاصيل عامة ولا يذكر القمح. تقدّم على خبر مجلس القمح من آذار بفضل التاريخ، مع أن المكان متساوٍ. في الحالة الأخيرة، خبر اجتماع سنغافورة يناقش صادرات المطاط ومشاركة ماليزيا. لكن النقطة المختارة من النص بعيدة، فتراجع من الثالث للسابع عشر. كل النتائج العشر بقيت مقبولة جزئيًا على الأقل، لذلك الدقة العادية ما أظهرت المشكلة.

**Presenter evidence · weighted contributions to D, off screen**

| Query | NEWID | Lexical | Semantic | Time | Place | Final |
|---|---:|---:|---:|---:|---:|---:|
| Q1 | 1842 | 0.1405 | 0.2244 | 0.1274 | 0.1500 | 0.6423 |
| Q1 | 275 | 0.2142 | 0.2271 | 0.1440 | 0.0000 | 0.5853 |
| Q8 | 18306 | 0.2238 | 0.2487 | 0.1500 | 0.1500 | 0.7725 |
| Q8 | 1674 | 0.2520 | 0.2607 | ≈0 | 0.1500 | 0.6626 |
| Q15 | 10615 | 0.2720 | 0.3146 | — | 0.1765 | 0.7630 |
| Q15 | 15424 | 0.3172 | 0.3363 | — | 0.0110 | 0.6644 |

Each entry is a normalized signal times its active weight. Totals use unrounded values. A dash means inactive.

- **Q1 · cocoa harvest, February 1987, Brazil.** NEWID 1, grade 2, rose from third to first. But 1842 on 4 March beat 275 on 2 March despite weaker text and a worse date. Its Brazil score was 1 against 0. P@10 moved from 0.70 to 0.50.
- **Q8 · wheat crop, June 1987, Canada.** Both Winnipeg points scored 1. The 2 June report beat the 4 March report despite weaker text. The first two hits were full matches, but P@10 fell from 1.00 to 0.80. The zero for a story about cereals and oilseeds is debatable.
- **Q15 · rubber exports, no date, Malaysia.** Time is inactive, so place receives 0.15/0.85. The shortage story rose from outside A’s top 20 to D’s fourth. The regional meeting story fell from third to 17th despite stronger lexical and semantic scores. Its **dateline is Singapore**. The local index records **body** as the point source, at (−5°, 120°), the Indonesia point. Its spatial score is 0.0621 against 1. A single point can miss a cross-border subject. The full grade for the regional story is a judgment call.
- Only Q1 and Q8 met the zero-above-positive screen. Q15 is the sole comparable nDCG regression and illustrates a partial match outranking a full one.

**Sources** — [Notebook 12, comparisons and diagnoses](../notebooks/12_error_analysis.ipynb), [final audit, three failures](FINAL_AUDIT.md), [contribution calculation](../src/error_analysis.py), [approved grades](../evaluation/relevance_judgments.csv), [point selection](../src/indexing.py). Ranks and component values come from local `data/retrieval_runs.json` under `runs` and `evidence`. Inspect the point and dateline using `GET /reuters21578/_doc/15424?_source=dateline,geopoint,geopoint_source,georeferences` on local Elasticsearch.

## Slide 13 — What we learned and what to try live

**Time** 6:37–7:00 · 23 s

**On screen**

**21,578 articles · four services · +26.29 percentage points in comparable nDCG@10**

One point can hide a cross-border story. Assisted judgments limit the evidence.

**Next** · Test multiple event locations and independently annotate a broader sample.

| Team | Contributions |
|---|---|
| Noor Khwaireh | Parsing, mapping, embeddings, indexing, ranking, analytics, API and web client |
| Omar Obaid | Project setup, date and place extraction, autocomplete, evaluation code and pooling |

AI assistance · coding, testing, presentation preparation and evaluation suggestions

[GitHub · noorkh0090/Smart-Spatio-Temporal-Document-Retrieval](https://github.com/noorkh0090/Smart-Spatio-Temporal-Document-Retrieval)

**Live demo → Can we find a story with no keywords?**

**Visual** — Lead with the result. Put the two contribution rows under the next step. Keep the repository link clickable. Use the question as the final green line and switch directly to the prepared terminal.

**Arabic speaker notes**

غطّينا الأرشيف كاملًا وتحسّن ترتيب النتائج الأكثر صلة. نور اشتغل على الفهرسة والترتيب والواجهة، وعمر على الاستخراج والاقتراحات وأدوات التقييم. استخدمنا الذكاء الاصطناعي في البرمجة والمراجعة وتحضير العرض. مستقبلًا بدنا نختبر أكثر من موقع للخبر وتقييمًا مستقلًا. خلّينا نجرّب الآن البحث بدون أي كلمة.

**Sources** — [Progress](PROGRESS.md), [Phase 11](handoffs/phase-11.md), [final audit](FINAL_AUDIT.md). Contribution examples are based on Git authorship, with names in the order provided by the team. Noor Khwaireh (`Noor kh`) authored b7380b7, 674aca0, 61d3761, a2873ea, 460815c, 348982a, 0a21628, f074810 and the final audit in 19ef84b. Omar Obaid (`omob2022-commits`) authored 44b2c9a, f3fc74f, 6881981, 8b48ba6, cb94999, 8f241a0, a9191e6, b358b85 and eb815b6. These examples describe code contributions without assigning individual judgment decisions.

---

## Live demo · 7:00–10:00

### Before the clock starts

Use the [README shortcuts](../README.md#shared-terminal-shortcuts) in two **new** project terminals using the trusted VS Code Reuters Bash or Reuters PowerShell profile. Prepare the existing populated index, installed models, cached MiniLM weights and `cache/ne50.geojson`. Keep Elasticsearch on loopback. Setup, downloads and rebuilding are outside the demo.

**Terminal 1** — On Linux with standalone Docker Engine, start the daemon first. Run the following from the repository root and keep this terminal open.

```sh
ir help
ir open
```

Bare `ir` prints help. **`ir open`** runs Docker Compose, waits for Elasticsearch, starts the local archive if needed and opens [Reuters Archive](http://127.0.0.1:8000/) in the browser. It also prints the URL. Repeating it reuses a running site.

**Terminal 2** — Verify the environment while the first terminal serves the site.

```sh
ir check
```

Submit Q1 once in the browser to load the models. Clear the search and have the saved notebook outputs ready in the editor. Leave the warmed server running. Use `ir docs` for [API documentation](http://127.0.0.1:8000/docs) if needed. Without the profile, replace `ir` with `python3 scripts/ir.py` on Linux or `python scripts/ir.py` on Windows. See the [dispatcher](../scripts/ir.py).

### Three-minute run

| Clock | Action and expected evidence | Arabic cue |
|---|---|---|
| 7:00–7:20 | Show the `ir open` startup in Terminal 1. Repeat `ir open` in Terminal 2 to reuse the running **Reuters Archive**. | شغّلنا الخدمة المحلية وجهّزنا الفهرس. الآن نفتح الموقع من الطرفية الثانية. |
| 7:20–7:40 | In **Search topic**, type `co`, pause at `coc`, then type `ao` to make `cocao`. Wait for suggestions. **BAHIA COCOA REVIEW** leads both ten-item lists. Press Escape. | أول حرفين ما بكفّوا. جرّبنا خطأ في ترتيب آخر حرفين، وبقي خبر باهيا أول اقتراح. |
| 7:40–8:20 | Select **Q1 · Cocoa harvest in Brazil**. Check `cocoa harvest`, `February 1987`, `Brazil`. Press **Search** and expand **View breakdown** on Reuters **1**. Score **0.8463**. Lexical 0.7578, semantic 0.8030, time 1.0000, place 1.0000. | الخبر منشور في ٢٦ شباط ومن مدينة سلفادور. المكان والوقت أخذوا الدرجة الكاملة. الأرقام المفتوحة هي درجات الإشارات قبل ضربها بالأوزان. |
| 8:20–8:50 | Select **Q5 · London on 15 June**. Show the empty topic, `15 June 1987` and `London`. Press **Search**. Expand Reuters **18395**, score **1.0000**. Only temporal and spatial scores appear. | تركنا الموضوع فارغًا. النظام وزّع الوزن بالتساوي بين اليوم والمدينة، وظهر خبر من لندن في التاريخ المطلوب. |
| 8:50–9:25 | Open **Geography**. Point to the top-ten table and numbered map. “U.S.” occurs 7,114 times in 3,277 articles. Scroll to **Reuters PLACES comparison**. The `usa` label covers 12,541 articles. | نفس الاسم ممكن يتكرّر في المقال. عدد الأخبار مختلف عن عدد المرّات، وتصنيف المحرّر يصف موضوع الخبر حتى لو الاسم ما ظهر حرفيًا. |
| 9:25–10:00 | Open **Timeline**. Show 21,577 dated articles and 179 empty days. Click **Crude oil near Persian Gulf**. The preset runs immediately. Show **38 articles**, 216 empty days and the daily bars. | في خبر واحد بلا تاريخ صالح. عند تطبيق شرط النفط والمسافة بقي ٣٨ خبرًا. بالبحث كانت المسافة تغيّر الترتيب، وهنا تحدّد أي خبر يدخل في العدّ. شكرًا لكم. |

After the demo, press Ctrl+C in Terminal 1 to stop Uvicorn. Use `ir stop` only when finished with Compose. The data volume is preserved.

### Backup plan

- **Browser fails, API works** — Try the printed loopback URL. If the browser still fails, use the terminal check below. It prints the suggestion, both leaders and score breakdowns, the leading place and the Gulf count. Show the captured map and chart alongside it.
- **Docker, Elasticsearch or API unavailable** — Switch promptly to the saved outputs in the editor. Introduce them with “هذه نتائج محفوظة من تشغيل سابق”. Show [07, handout examples](../notebooks/07_title_autocomplete.ipynb), [08, final hybrid Q1 and Q5](../notebooks/08_search_ranking.ipynb) and [09, map and daily counts](../notebooks/09_analytics.ipynb). Use the two screenshots on slide 9 if SVG rendering fails. Keep the same demonstration order. Do not rerun cells or rebuild during the talk.

With the project environment activated, run `python` in Terminal 2 and paste this block into the interpreter. It reads the same local endpoints as the page.

```python
import json
from urllib.parse import urlencode
from urllib.request import urlopen

def read_api(route, **params):
    url = "http://127.0.0.1:8000/api/" + route + "?" + urlencode(params)
    with urlopen(url, timeout=30) as response:
        return json.load(response)

print(read_api("autocomplete", q="cocao")[0])
print(read_api("search", text="cocoa harvest", time="February 1987", place="Brazil")[0])
print(read_api("search", time="15 June 1987", place="London")[0])
print(read_api("analytics/geo")["places"][0])
days = read_api("analytics/timeline", text="crude oil", place="Persian Gulf")
print(len(days), sum(day["count"] for day in days))
```

## References and disclosure · presenter appendix

- Hamed Abdelhaq, [IR Course Project — Smart Spatio-Temporal Document Retrieval](../IR-Project-Handout_Fall_2026-2027.docx.pdf), 29 November 2026, §§1–7. Project evidence comes from the [final audit](FINAL_AUDIT.md), executed notebooks and source files linked above.
- **Reuters-21578, Distribution 1.0**, research and teaching only. David D. Lewis, [collection README](../data-project-IR/README.txt), 1997. [UCI collection record](https://archive.ics.uci.edu/dataset/137/reuters+21578+text+categorization+collection).
- Parsing and NLP use [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/bs4/doc/), [spaCy en_core_web_lg](https://spacy.io/models/en#en_core_web_lg) and [dateparser](https://dateparser.readthedocs.io/en/latest/).
- The offline resolver uses [PyWorldAtlas 0.13.1](https://pypi.org/project/pyworldatlas/0.13.1/) and bundled [GeoNames](https://www.geonames.org/) data (CC BY 4.0). Country support uses [Natural Earth](https://www.naturalearthdata.com/) 1:50m boundaries v5.1.2, [pycountry](https://pypi.org/project/pycountry/), [Shapely](https://shapely.readthedocs.io/) and [pyproj](https://pyproj4.github.io/pyproj/stable/).
- [Sentence Transformers](https://sbert.net/) with pretrained [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). N. Reimers and I. Gurevych (2019), [Sentence-BERT](https://aclanthology.org/D19-1410/).
- [Elasticsearch 8.15](https://www.elastic.co/guide/en/elasticsearch/reference/8.15/index.html), server 8.15.5 and Python client, [Docker Compose](https://docs.docker.com/compose/), [FastAPI](https://fastapi.tiangolo.com/) and Uvicorn. The [dependency list](../requirements.txt) and [setup instructions](../README.md) identify the project environment.
- **AI disclosure for the report and discussion** — Codex assisted with implementation, tests, notebooks, auditing, documentation and this presentation. Assistance also covered selecting short temporal articles, proposing dates and developing rules for suggested relevance grades. The reviewer checked the temporal examples with suggestions and predictions visible. The team reviewed and approved the retrieval grades. Independent blind grading and course acceptance of the assisted temporal procedure remain unverified.
