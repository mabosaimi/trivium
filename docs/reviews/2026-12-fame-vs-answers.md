# Fame against what people answered

The engine ranks a thing by how much its wiki reads it. This sets that rank against the one public record found of what people got right in a quiz. Read on 2026-12-25 with scratch scripts, on the page views the English trial build had stored and seven older months loaded for the comparison.

- Views and right answers rise together: weakly over all pages (+0.14), clearly for people (+0.38).
- Views from ten years back do better than today's: +0.24 against +0.14 on the same pages.
- The record fits the question poorly, so this is a first look, not a proof.

## The record

Quizbowl questions played on Protobowl, published on Hugging Face with the [CAIMIRA paper](https://arxiv.org/abs/2410.06524):

- [`mgor/protobowl-11-13`](https://huggingface.co/datasets/mgor/protobowl-11-13), MIT: 782 questions of middle-school level, each with the English Wikipedia title of its answer.
- [`mgor/protobowl-11-13-agent-responses`](https://huggingface.co/datasets/mgor/protobowl-11-13-agent-responses), no licence stated: what 35 groups of players answered. None of it is copied here, only figures computed from it.

A group is 1 to 15 players pooled so that together they cover more questions, and its answer is its majority's. The questions were written by about 2013: they name nothing later as news, and 2014 and 2016 as years to come. When they were played is not in the record. There are 21,667 group answers, 82.9% of them right.

A page's score is the share of the answers to its questions that were right. The 678 titles lead to 675 pages today, 51 of them through a redirect, and a few of those to a page the question did not mean. 618 are among the 200,000 most-read pages in most of the twelve months to November 2026, which is as far down as the engine stores views. A page has 6 to 88 answers, 29 at the median.

The score is noisy. Computed from each half of the groups, it agrees with itself at +0.49, which makes about 0.66 for all groups together. Nothing can agree with it better than that.

## Views against right answers

The rank correlation between a page's views in its median month and its score. The range is a 95% interval from 2,000 resamples of the pages.

| pages | n | correlation | 95% |
|---|---|---|---|
| all | 618 | +0.14 | +0.06 to +0.21 |
| ranked inside their quiz category | 616 | +0.20 | +0.12 to +0.28 |
| science | 151 | +0.35 | +0.20 to +0.48 |
| history | 128 | +0.35 | +0.18 to +0.50 |
| literature | 94 | +0.10 | -0.12 to +0.30 |
| pop culture | 63 | -0.08 | -0.30 to +0.16 |
| fine arts | 61 | +0.17 | -0.09 to +0.40 |
| geography | 46 | -0.15 | -0.44 to +0.17 |
| mythology | 34 | +0.27 | -0.10 to +0.55 |
| religion | 32 | +0.15 | -0.23 to +0.48 |

By fifth of the pages, least read first, the score averages 79%, 80%, 84%, 82% and 84%.

## By what the engine makes of a page

The pages were sorted by the rules of `profiles/reference-en.yaml`, in a scratch state that held them as its candidates. 443 are things with a kind, 148 of them people. 172 have no kind: a circle, a liver, a sonnet. Three are left out for other reasons.

| the engine's verdict | n | correlation | 95% | mean score | median views |
|---|---|---|---|---|---|
| a person | 148 | +0.38 | +0.23 to +0.51 | 77% | 83,742 |
| another thing with a kind | 295 | +0.07 | -0.04 to +0.19 | 84% | 68,403 |
| no kind | 172 | +0.33 | +0.19 to +0.46 | 84% | 17,776 |

This split was made after the first table was read, so it is a lead and not a test.

- **People** follow their views. Among the things under politics, 48 of 56 of them politicians and rulers, the correlation is +0.58.
- **Places and works** do not. Every country a middle-school question asks for is well known, and what makes the question hard is its clues: Singapore is read 326,000 times a month and was missed by 38%.
- **No kind** follows its views too, though the engine drops these pages. The misfits are everyday things nobody looks up: a circle, a liquid, an eye, each read 11,000 to 15,000 times a month and answered right by nearly all.

When this was first read, 216 pages had no kind. The rows added since gave one to 44 of them: Greek and Egyptian gods, languages, constellations, substances. What is left is mostly concepts: a black hole, pi, a tornado, a piano, a heart.

## Views then and now

The monthly files name their pages from December 2015 on. The older window here is the seven months from then to June 2016. Each page's median month of those seven, against its median month of the twelve to November 2026:

| pages | n | then | now | then minus now, 95% |
|---|---|---|---|---|
| all | 618 | +0.24 | +0.14 | +0.07 to +0.14 |
| a person | 148 | +0.46 | +0.38 | +0.03 to +0.15 |
| another thing with a kind | 295 | +0.16 | +0.07 | +0.04 to +0.15 |
| no kind | 172 | +0.30 | +0.33 | -0.14 to +0.08 |

The two windows rank the pages much alike, at +0.89, and still the older one tells more about the answers. It is a few years after the questions were written, the newer one more than ten. The likely reading is that views say most about what people know near the time they are counted, and that the tables above, on today's views, run low. For the pages with no kind the two windows do the same.

## The lean toward the wiki

Fame adds to the views a lean toward what the wiki reads more than the world does. On these pages the lean runs the other way: alone it has a correlation of -0.14 (-0.21 to -0.06) with the score.

| fame with the lean weighted at | correlation |
|---|---|
| 0 | +0.14 |
| 0.05, as in the English profile | +0.13 |
| 0.25, the default | +0.09 |
| 0.5 | +0.05 |

The world's reading alone, the global rank the lean divides by, reaches +0.18 (+0.11 to +0.25). The questions are school knowledge, which every language reads, and what English Wikipedia reads more than the world is mostly entertainment. So this says a strong lean would be wrong for English on school subjects. It says nothing of a wiki that is its audience's own, nor of the home boost, which the English profile does not use.

## What this cannot say

- Every answer was chosen to be knowable by one audience. Four pages in five lie between 64% and 96% right, so there is little to tell apart.
- A question's writer sets its difficulty with the clues, whatever the answer.
- The players are quizbowl regulars, not a general audience, and a group's answer is a majority's.
- The newer views are from more than ten years after the questions were written, and when the answers were given is not known. The older window is seven months where the newer is twelve.

An app's own answers, about the things it shows to the people it serves, remain the real test.
