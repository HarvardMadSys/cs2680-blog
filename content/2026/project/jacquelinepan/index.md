---
title: "CourseLens: one click to a cited summary of Harvard course evaluations, and what seven models get wrong"
date: 2026-12-06
authors: ["Jacqueline Pan"]
summary: "A Chrome extension that puts a cited AI summary of a course's Q Reports inside Harvard's course search. On 110 held-out courses, with seven models writing the summaries, it replaces a six-step lookup with one click and takes 50% to 68% less time than reading the comments at the median, but more time when a report has five comments or fewer. A judge model found 72% to 97% of the claims fully supported, depending on the model."
tags: ["evaluation", "summarization", "llm-judge", "chrome-extension"]
draft: false
toc: true
mermaid: true
cover: "cover.webp"
coverAlt: "A course card in search results with the CourseLens panel open under it: three short paragraphs on workload, course material and grades, each claim followed by a small numbered marker, exact ratings on the left, one marker opened to show the student comment behind it, and a grading breakdown with weights. Black circles with the letters A to E mark the magnifier button, the summary text, the opened source, the ratings and the grading breakdown."
coverCaption: "The CourseLens panel, drawn with a made-up course, because real Q Report content is restricted to the Harvard community. The letters A to E are explained under Design."
---

CourseLens is a Chrome extension for Harvard's course search. One click on a course opens a three-paragraph summary of what past students wrote in its course evaluations, with a source marker after every claim. I tested it on 110 held-out courses, that is, courses I never used to tune it, and had seven models write the summaries from the same prompts. It replaced a six-step lookup with one click. Depending on the model, it took 50% to 68% less time than reading the comments (median), but for 16 of the 72 courses that have comments, reading them was faster with every model. One more model, used as a judge, found 72% to 97% of the claims fully supported by the evaluations, depending on the model that wrote them. This post also looks at the claims that were not.

<!--more-->

## The problem and the gap

Harvard students choose courses on [my.harvard](https://my.harvard.edu/). What past students said about a course is in its Q Reports (the end-of-term evaluations), and the grading scheme is in its syllabus. Each sits on a different site behind the Harvard login.

A Q Report has two parts: rating tables, with one row per survey question (for example the overall course rating, or the hours of work per week), and the comments students wrote. There is one report for each past offering of a course, that is, for each term it was taught.

![Three rows of tiles, one tile per step, blue for a click and gray for a page load. By hand, one Q Report: six tiles. By hand, three Q Reports of the course: ten tiles. CourseLens, the same three Q Reports: one tile, a click, and the summary opens on the search page.](steps.svg "Figure 1. The shortest route from a course in the my.harvard search results to its Q Reports, by hand and with CourseLens. A step is a click or a page load, counted on the live sites. Three is the number of reports CourseLens read for the median course.")

Six steps is the shortest route to one report of one course, before any reading. Comparing several courses repeats it for each.

The existing options do not close this gap:

- **MIT OpenGrades**, a course review site, lists Harvard courses as catalog entries only. Of the 150 courses in my test sample (described under Evaluation method), 25 are listed and none has a review (looked up on 3 Dec 2026).
- **A general AI assistant** cannot reach pages behind the Harvard login, so the student still has to find and copy the comments.
- **Coursicle**, a schedule planner, has no Q Report feedback.

So the baseline is the manual route. The question: can a summary inside the search page give the same information in less time and fewer steps, and how much of what it says is true?

## Design

The picture at the top of this post is the panel that one click opens under a course. The black letters A to E are labels I added:

- **A** The magnifier button CourseLens adds to every course card in the search results.
- **B** The summary: three paragraphs on workload, course material and grades. Every claim ends in a marker that names its source. A number is a student comment, and a T (such as `T4`) is a row of a rating table.
- **C** A click on a marker shows the comment or table row behind the claim, and links to that passage of the Q Report.
- **D** Hours and ratings beside the school average. Ordinary code (a parser) copies these numbers from the report's tables. The model does not write them.
- **E** The grading breakdown, which the model extracts from the syllabus.

What happens after the click. One branch reads the Q Reports and produces the summary, the other reads the syllabus and produces the grading breakdown:

```mermaid
flowchart TD
  A["Click the magnifier on a course card"] --> B["Find the course's Q Reports<br/>(with the student's own Harvard login)"]
  B --> C["Pick up to 3 reports:<br/>the upcoming instructor's first, last 5 years"]
  C --> D["Parse the rating tables and every comment.<br/>Give each table row and each comment a source number"]
  D --> E["Model writes 3 paragraphs<br/>and cites a source after each claim"]
  E --> F["Panel inside the search page"]
  A --> G["Find and read one syllabus PDF"]
  G --> H["Model extracts graded components, each with a quote.<br/>Code checks the quote is in the syllabus"]
  H --> F
```

Five decisions matter for the evaluation:

- **The student's own login.** The extension fetches the reports in the browser, one course per click. No server holds Harvard's data, which is also why there is no public demo.
- **Report selection is a rule, not a model decision.** CourseLens reads the reports of at most three past offerings from the last five years, and takes the upcoming instructor's first.
- **Every claim cites a source.** Comments are numbered and rating rows have references such as `T4`. The numbers shown beside the text (D) come from the parser, not from the model. For the syllabus, code checks that each quoted sentence is in the syllabus word for word.
- **The model is a setting.** The extension can call any of the seven models compared below. Its default is GPT-6.2 Sol, the most accurate of them.
- **Low reasoning effort.** The model is set to reason as little as possible before it answers, so the text starts streaming quickly. This costs accuracy, as "What did not work" shows.

## Evaluation method

**Baselines.** For the tool, the manual route on Harvard's sites: find the report, then read its comments. For the summaries, seven models get the same prompts, so each is a baseline for the others. OpenGrades had no data to compare.

**Workload.** A random sample of 150 courses listed for Spring 2027, 30 from each of five Harvard schools. I drew it after the last change to the prompt, so none of these courses was used to tune the prompt. That is what "held-out" means here.

| School | Courses sampled | Have a Q Report | Have written comments |
|---|---|---|---|
| FAS (Arts and Sciences) | 30 | 20 | 19 |
| HGSE (Education) | 30 | 25 | 25 |
| HKS (Kennedy School) | 30 | 26 | 0 |
| HMS (Medical School) | 30 | 11 | 0 |
| HSPH (Public Health) | 30 | 28 | 28 |
| **All** | **150** | **110** | **72** |

Each of the seven models writes a summary for each of the 110 courses with a Q Report, so accuracy is measured on 770 summaries. Time is compared on the 72 courses with written comments, because the manual baseline is reading those comments. HKS and HMS reports are rating tables only.

**Metrics.**

| Question | Measure |
|---|---|
| Steps | Clicks, searches and page loads on the shortest route |
| Time | With CourseLens: the wait for the summary plus the time to read it. By hand: the time to read every comment of the latest report. Reading time is the number of words divided by 238 words per minute (Brysbaert, 2019). Nobody was timed |
| Accuracy | A separate model, the judge, splits each summary into single claims and checks each one against the source: the rating tables and comments that the summary was written from. Each claim gets one of the four verdicts below |
| Citations | Share of claims with a citation, and share of cited claims that a cited source backs |
| Cost | Latency, tokens and charge per summary, as the course's model gateway reports them (see Protocol) |

| Verdict | The judge gives it when |
|---|---|
| Supported | The source says it |
| Partly supported | The gist is in the source, but a detail is off: a number, how common something is, or wording stronger than the source |
| Unsupported | Nothing in the source says it |
| Contradicted | The source says otherwise |

Three terms follow from these verdicts. **Accuracy** is the share of claims marked supported. A **flagged** claim has one of the other three verdicts. A **serious error** is an unsupported or contradicted claim.

**Protocol.** There is one run:

- **Same prompts for every model.** For each of the 110 courses, the reports were fetched and parsed once and the prompt was stored. Each of the seven models then got the same 110 prompts and wrote one summary per course: 770 summaries. The prompt was not adapted to any model.
- **One gateway.** All seven were called through the course's model gateway, a single API in front of the model providers. One request ran at a time, and the order of the models shifted by one with every course.
- **Low reasoning effort**, as in the extension. The exception is Claude Haiku 4.5, which ran at its default, because on this gateway "low" turns extended reasoning on for it.
- **The judge** is Claude Fable 5.1 at high reasoning effort. It was not told which model wrote a summary. On a made-up course with six planted errors, it caught 6 of 6 and accepted 7 of 7 correct statements.
- **Intervals** are 95% bootstrap intervals, computed by resampling the courses.

## Results

### Steps

One click instead of six for one report, and instead of ten for the three reports CourseLens reads (Figure 1). At HSPH, course pages do not link to the evaluations, so the manual route also needs a search: 8 steps to one report and 12 to three. These are counts on the shortest route. I did not observe anyone.

### Time

With CourseLens the time is about the same for every course. The full summary is there 5 to 11 s after the click (median, depending on the model), and reading its 114 to 205 words takes another 29 to 52 s. The time to read the comments depends on how many there are, from two words to 5,581.

![Dot plot with a log time axis and one column per course, for 72 courses in order of the words of comments in their latest report. A marker in each column shows the time to read those comments. The markers rise from under a second for 2 words to 23 minutes for 5,581 words. A gray bar in each column shows the time with CourseLens, from the fastest to the slowest of seven models. The bars stay near one minute in every column. For 16 courses on the left the marker is below its bar, for 10 it is inside the bar, and for 46 it is above.](time-per-course.svg "Figure 2. Time to learn what past students said, for the 72 courses with written comments. Each column is one course. Marker: the time to read every comment of its latest Q Report. Gray bar: the time with CourseLens for the same course (waiting for the summary, then reading it), from the fastest to the slowest of the seven models. Both times are modelled, not observed. FAS is Arts and Sciences, HGSE Education, HSPH Public Health.")

For 46 of the 72 courses, CourseLens is faster with every model. For 16, reading the comments is faster with every model, and the other 10 depend on the model. The left side of the figure shows why: when a report has only a few comments, the summary is longer than what it summarizes. In this sample, reading is faster with every model below about 130 words of comments, and CourseLens is faster with every model above about 280. The split follows school lines. HGSE reports are long, and CourseLens is faster for all 25 HGSE courses with every model. HSPH reports are short, and reading is faster for 13 of the 28 HSPH courses with every model.

To put one number on a model: time saved is 1 − (time with CourseLens ÷ time to read the comments), computed for each course. A negative value means CourseLens takes longer. Figure 3 gives the median over the 72 courses.

![Horizontal bars of the median time to learn what past students said. GPT-6.2 Sol: 39 seconds, 68% saved, 95% interval 51 to 82. GPT-5.6 Terra: 55 seconds, 56%, 36 to 79. GPT-5.6 Luna: 56 seconds, 56%, 26 to 79. Claude Opus 5: 63 seconds, 50%, 20 to 74. Gemini 3.8 Flash: 52 seconds, 60%, 39 to 79. Claude Sonnet 5: 58 seconds, 58%, 18 to 75. Claude Haiku 4.5: 63 seconds, 50%, 18 to 75. Reading the comments by hand: 132 seconds.](time-by-model.svg "Figure 3. Median time to learn what past students said, over the 72 courses with written comments. Blue bars: with CourseLens (waiting for the summary, then reading it), by the model that wrote the summary, most accurate model first. Gray bar: reading the comments. Right column: the median time saved against the gray bar, with a 95% interval.")

Every model lands between 39 and 63 s against 132 s for reading, a median saving of 50% to 68%. My project proposal claimed at least 50% less time. The median meets that for every model, but only for GPT-6.2 Sol does the whole interval stay above 50%. The intervals are wide and overlap, because the saving depends far more on the course than on the model. GPT-6.2 Sol is fastest because its summaries are shortest, not because it answers faster: its answer takes 3.2 s and GPT-5.6 Luna's takes 3.3 s.

The median hides the split of Figure 2. The table groups the courses by the number of comments in the latest report. Reading time is the median of a row's courses. The three CourseLens columns give the lowest and the highest of the seven models: the median time, the median time saved, and the number of courses where CourseLens is faster.

| Comments in the report | Courses | Reading the comments | With CourseLens | Time saved (median) | Faster in |
|---|---|---|---|---|---|
| 1 to 5 | 25 | 31 s | 34 to 57 s | **−79% to −12%** | 5 to 11 of 25 |
| 6 to 30 | 22 | 2.2 min | 41 to 63 s | 50% to 68% | 17 to 20 of 22 |
| 31 or more | 25 | 9.9 min | 46 to 73 s | 88% to 92% | 25 of 25 |
| **All** | **72** | **2.2 min** | **39 to 63 s** | **50% to 68%** | **47 to 56 of 72** |

A time saved of −79% means CourseLens takes 1.79 times as long as reading the comments. Figure 4 shows the same three groups for each model:

![Grouped bars for seven models. Each group has three bars: the median time saved for courses with 1 to 5 comments, 6 to 30 comments, and 31 or more. The first bar of every group is below zero, from minus 12 for GPT-6.2 Sol to minus 79 for Claude Sonnet 5. The second bars are between 50 and 68, and the third between 88 and 92.](time-saved-by-model.svg "Figure 4. Median time saved against reading the comments (%), by model, for courses whose latest report has 1 to 5, 6 to 30, or 31 or more written comments. Below 0% the summary takes longer than the comments it summarizes.")

No model fixes the short-report problem. With 31 or more comments every model saves 88% to 92%. With five or fewer every model is slower than reading, and the shortest writer (GPT-6.2 Sol) loses least. For such a report CourseLens should show the comments themselves.

### Accuracy

Figure 5 and the table under it give the main result: the share of each model's claims that the judge marked supported.

![Scatter plot of seven models. Horizontal axis: cost per 1,000 summaries on a log scale from 1 to 50 US dollars. Vertical axis: share of claims supported, from 65% to 100%. GPT-6.2 Sol is highest at 97.4% for about 13 dollars. GPT-5.6 Luna is cheapest at 1.29 dollars with 88.0%. Claude Haiku 4.5 is lowest at 71.9%.](accuracy-vs-cost.svg "Figure 5. Accuracy (the share of claims the judge marked supported) against the cost of 1,000 summaries, for seven models on the same 110 prompts. Whiskers are 95% intervals. The vertical axis starts at 65%.")

The same models as a table, most accurate first. "Serious errors" counts a model's unsupported and contradicted claims. "Answer takes" is the median time from sending the prompt to the end of the model's answer. The wait after a click is longer, because the extension first fetches the reports. Tokens are means per summary, and the cost is for 1,000 summaries.

| Model | Supported (95% interval) | Serious errors | Answer takes | Tokens in / out | USD per 1,000 |
|---|---|---|---|---|---|
| GPT-6.2 Sol | **97.4%** (96.5 to 98.1) | **0** | **3.2 s** | 4,360 / 190 | 12.80 |
| GPT-5.6 Terra | 90.2% (88.9 to 91.4) | 21 | 5.0 s | 4,360 / 376 | 13.24 |
| GPT-5.6 Luna | 88.0% (86.6 to 89.4) | 19 | 3.3 s | 4,360 / 351 | **1.29** |
| Claude Opus 5 | 86.8% (85.3 to 88.5) | 35 | 8.4 s | 6,384 / 453 | 43.42 |
| Gemini 3.8 Flash | 86.6% (84.7 to 88.5) | 21 | 3.9 s | 4,614 / 276 | 4.49 |
| Claude Sonnet 5 | 80.3% (78.3 to 82.3) | 41 | 7.0 s | 6,384 / 434 | 17.18 |
| Claude Haiku 4.5 | 71.9% (69.5 to 74.4) | 159 | 4.2 s | 4,684 / 335 | 7.25 |

GPT-6.2 Sol, the extension's default model, is the most accurate and the fastest of the seven, and had no serious error in 110 summaries. GPT-5.6 Luna reaches 88% at a tenth of Sol's price. The three Claude models rank fourth, sixth and seventh, and Claude Sonnet 5 is beaten on accuracy, speed and cost at once by four of the other six models. The prompts are identical for all seven. The input token counts still differ, because each provider counts tokens its own way.

One caution: accuracy per claim rewards saying less. GPT-6.2 Sol writes 114 words per summary (median) and makes 1,360 claims in all, where the others write 161 to 205 words and make 1,698 to 2,255 claims. Whether its shorter summaries leave out something a student needs, I did not measure.

The same claims by school, the seven models together. "Supported" is a share of the school's claims, "Contradicted" is a number of claims, and the last column is the share of cited claims that are backed by a source they cite.

| School | Summaries | Claims | Supported | Contradicted | Citations that back their claim |
|---|---|---|---|---|---|
| FAS | 140 | 2,955 | 86% | 2 | 97% |
| HGSE | 175 | 3,828 | 84% | 16 | 95% |
| HKS | 182 | 2,914 | 84% | 19 | 96% |
| HMS | 77 | 409 | 99% | 0 | **26%** |
| HSPH | 196 | 3,328 | 85% | 20 | 97% |
| **All** | **770** | **13,434** | **85%** | **57** | **95%** |

Of 13,434 claims, 11,438 are supported (85%), 1,700 partly supported, 239 unsupported and 57 contradicted. Of the 12,378 claims that state something, 97% carry a citation. The other 1,056 claims say that the report does not mention a topic. By model, 90% (Claude Haiku 4.5) to 99% (GPT-6.2 Sol) of the cited claims are backed by a source they cite. The 310 numbers shown beside the text (D in the picture at the top) do not come from a model, and all of them match a second, separately written parser.

The table hides two things:

- **The models differ most on HKS**, whose reports are rating tables only. The four schools other than HMS look alike in the table (84% to 86%), but on HKS the models run from 59.5% supported (Claude Haiku 4.5) to 99.6% (GPT-6.2 Sol).
- **The HMS row is a failure that its 99% hides.** HMS reports hold only a few rating tables, so 357 of the 409 HMS claims are sentences saying that the report does not cover a topic. The judge marks almost all of them supported, but they tell a student nothing. And of the 175 HMS claims that carry a citation, only 26% are backed by a source they cite. The rest point at a table row that does not back the sentence.

### What did not work

- **A "count before you quantify" rule in the prompt** raised the share of supported claims on three pilot courses, but the model then reasoned for 10 to 20 s before its first word. I dropped it. Reasoning effort showed the same trade on those courses: the default effort was more accurate than low effort, and slower.
- **Dropping "the data does not say" sentences.** In development, most contradicted claims were sentences saying that the report does not mention a topic, when one overlooked comment did. I told the model to leave such sentences out. That cut contradicted claims, but the share of supported claims did not move. And the sentences did not go away: the seven models wrote 1,056 of them in the held-out run, and 22 of the 57 contradicted claims are among them.
- **The grading breakdown** is checked only automatically, on 15 syllabi: 10 gave a breakdown, and 61 of its 62 quotes were found word for word. The syllabus site's policy limits how many may be read, and nobody compared the weights by hand.

## Why accuracy is not 100%

This section looks at the 1,996 flagged claims of the seven models together: the 1,700 partly supported, 239 unsupported and 57 contradicted ones. The judge writes a short note on every claim it flags, saying what is wrong. I sorted the claims into six kinds of error by keyword rules on these notes. The rules are not hand labels and were checked on a sample of the notes only, so the counts at the edge between two kinds are approximate.

![Horizontal stacked bars for six kinds of error, each with an example under its name. How many students said it: 609 claims. Meaning of a rating row: 281. Not in the source: 583. A source misread or overstated: 391. Wrong number: 93. Not mentioned when it is: 39. Most of each bar is partly supported claims. Unsupported claims are a visible share of the not-in-the-source and rating-row bars. Contradicted claims are a visible share of the wrong-number and not-mentioned bars.](error-types.svg "Figure 6. What the 1,996 flagged claims got wrong, the seven models together. One bar per kind of error, with an example under its name. The shade is the judge's verdict.")

The same six kinds with their likely causes. The causes are my reading of the prompt and the notes, not a measurement.

| Kind of error | Flagged claims | Example | Likely cause | How serious |
|---|---|---|---|---|
| How many students said it | 609 | "Students say" for a point one comment makes | The prompt asks for counts, and at low effort the models do not count | Low: the point is real, and 605 of the 609 are only "partly supported". But an anecdote reads as a consensus |
| Meaning of a rating row | 281 | An HKS row labelled only "Readings" becomes "heavy reading" | The row reaches the model with a bare label | Medium: the number is right, the meaning is a guess |
| Not in the source | 583 | The summary says what the grade is based on, and no comment or table does | The prompt asks what is graded, and comments rarely say: 258 of the 583 are about grading | Highest in total: 177 of the 296 serious errors |
| Misread or overstated | 391 | "3 to 5 readings a week" becomes "1 to 5" | Compression into four sentences | Mostly low: 360 of the 391 are "partly supported" |
| Wrong number | 93 | 60% written as 80% | The model adds up table columns itself | High per claim: 15 of the 57 contradictions |
| "Not mentioned" when it is | 39 | The summary says the report has nothing on feedback, and it has ratings for it | One overlooked source is enough | Highest per claim: 22 of the 39 are contradicted. But rare |

The mix follows the kind of report. In the three schools with written comments (FAS, HGSE, HSPH), "how many students said it" and "not in the source" lead, with 598 and 550 of the 1,535 flagged claims. In HKS, whose reports are tables only, 336 of the 456 flagged claims are a row's meaning or a wrong number.

### Which errors depend on the model

Figure 7 splits each model's flagged claims into the six kinds. The models make different numbers of claims, so it counts flagged claims per 100 claims.

![Horizontal stacked bars for seven models, most accurate first, showing flagged claims per 100 claims in six kinds. Each kind is listed with an example above the bars. Totals: GPT-6.2 Sol 2.6, GPT-5.6 Terra 9.8, GPT-5.6 Luna 12.0, Claude Opus 5 13.2, Gemini 3.8 Flash 13.4, Claude Sonnet 5 19.7, Claude Haiku 4.5 28.1. The first segment, how many students said it, has a similar length for six of the models. The segments for meaning of a rating row and for not in the source grow from almost nothing to the largest.](error-types-by-model.svg "Figure 7. Flagged claims per 100 claims, by kind of error, for each of the seven models. A bar's total length is 100 minus the model's accuracy in Figure 5.")

The numbers behind Figure 7. Each row is one kind of error with an example. The columns are the seven models under short names, from the most accurate to the least, in flagged claims per 100 claims.

| Kind of error | Sol | Terra | Luna | Opus 5 | Gemini | Sonnet 5 | Haiku |
|---|---|---|---|---|---|---|---|
| **How many students said it.** "Students say" for a point one comment makes | 1.3 | 3.6 | 4.7 | 5.1 | 4.1 | 6.5 | 5.2 |
| **Meaning of a rating row.** A row labelled only "Readings" becomes "heavy reading" | 0.0 | 1.3 | 1.3 | 1.0 | 1.2 | 3.4 | 5.5 |
| **Not in the source.** The summary says what the grade is based on, and no comment or table does | 0.2 | 2.5 | 3.6 | 3.8 | 4.5 | 5.7 | 8.5 |
| **Misread or overstated.** "3 to 5 readings a week" becomes "1 to 5" | 1.0 | 1.8 | 1.8 | 2.6 | 2.9 | 3.0 | 6.3 |
| **Wrong number.** 60% written as 80% | 0.1 | 0.5 | 0.6 | 0.4 | 0.4 | 0.8 | 1.8 |
| **"Not mentioned" when it is.** The summary says the report has nothing on feedback, and it has ratings for it | 0.0 | 0.1 | 0.2 | 0.3 | 0.2 | 0.3 | 0.8 |
| **All flagged claims** | **2.6** | **9.8** | **12.0** | **13.2** | **13.4** | **19.7** | **28.1** |

Three things stand out:

- **Counting goes wrong for every model.** Six of the seven make 3.6 to 6.5 "how many students said it" errors per 100 claims. The least accurate model, Claude Haiku 4.5 (5.2), is no worse at it than Claude Opus 5 (5.1).
- **Filling in what the source does not say separates the models.** "Not in the source" runs from 0.2 to 8.5 and "meaning of a rating row" from 0.0 to 5.5. Together these two kinds are more than half of the gap between the best and the worst model.
- **Bare labels do not force an error.** GPT-6.2 Sol read the same HKS rows with their bare labels and has no flagged claim about a row's meaning.

### How serious is it?

A student reads a whole summary, not single claims. So the table sorts each model's 110 summaries into three groups: nothing flagged, only imprecise claims (every flagged claim is "partly supported"), and at least one serious error (an unsupported or contradicted claim).

| Model | Nothing flagged | Only imprecise claims | At least one serious error |
|---|---|---|---|
| GPT-6.2 Sol | **79** | 31 | **0** |
| GPT-5.6 Terra | 26 | 69 | 15 |
| GPT-5.6 Luna | 23 | 71 | 16 |
| Claude Opus 5 | 19 | 65 | 26 |
| Gemini 3.8 Flash | 31 | 64 | 15 |
| Claude Sonnet 5 | 14 | 68 | 28 |
| Claude Haiku 4.5 | 12 | 32 | 66 |

With the default model, GPT-6.2 Sol, 79 of 110 summaries have nothing flagged and none has a serious error. With the other six, most summaries have at least one imprecise claim, and 15 to 66 of the 110 have a serious error. That is acceptable for a first pass when every claim is one click from its source. It is not good enough to quote as fact.

### What would fix it

The simplest fix is a more accurate model: GPT-6.2 Sol makes almost none of the "meaning of a rating row" and "not in the source" errors. Beyond the choice of model, four of the six kinds come from my prompt asking for something the data does not hold, or from my parser passing something the model has to guess:

1. Count in code: flag a sentence that says "students" and cites one comment. This targets "how many students said it".
2. Sum response tables in the parser, so the model does no arithmetic. This targets "wrong number".
3. Pass the question wording of every rating row. This targets "meaning of a rating row".
4. Take what is graded from the syllabus, not from comments. This targets "not in the source".

The first targets the one kind of error that every model makes. I have not built any of them.

## Limitations and threats to validity

- **Time and steps are modelled, not observed.** Nobody was timed, and task success was not measured.
- **Accuracy is an AI judge's opinion.** No claim was labelled by a person. The judge is a Claude model, like three of the seven models it judged. A second judge (Claude Fable 5.2) on 17 or 18 summaries per model came out between 0.2 points higher and 7.7 points lower, and the ranking held except for one swap.
- **Faithful is not complete.** No metric checks what a summary leaves out, and the most accurate model writes the shortest summaries.
- **One prompt, and one summary per course and model.** The prompt was not adapted to any model, and run-to-run variation is not in the intervals.
- **Coverage.** Only 72 of the 150 sampled courses have written comments to summarize. For the other 38 courses with a Q Report, the summary restates rating tables in prose.

## Goals

My project proposal set goals at three levels: 75%, 100% and 125% of the planned work.

| Goal | What the proposal asked for | What happened |
|---|---|---|
| 75% | A working extension that shows Q Report summaries, with baseline measurements | Reached |
| 100%, build | The grading breakdown and summaries linked to their evidence | Reached |
| 100%, evaluation | A user study with 30 tasks, an ablation, and a hand check of the grading breakdowns | Changed. Time and steps are modelled and accuracy is judged by a model, on 110 held-out courses with seven models writing the summaries. The ablation and the hand check were not run |
| 125% | Course recommendation from a question in plain language | Not attempted |

## Repository and demo

- Repository: [github.com/Jacquelineplj/CourseLens](https://github.com/Jacquelineplj/CourseLens)
- No public demo: CourseLens needs a Harvard login and reads restricted pages. The panel at the top of this post shows the interface with a made-up course.

## AI use

- Project: Language models write the summaries, and another one judges them. I used Claude Code to write most of the extension and the evaluation harness, to run the evaluations
- Post: the draft, I used LLM for the figures and table. I chose the design, the metrics, the samples and the held-out protocol, and checked the numbers against the result files.


Cost: USD 10.96 for the 770 summaries, and USD 172.99 for judging 679 of them through the gateway. The other 91 were judged through the local Claude Code command line.
