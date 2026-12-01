# Standard operating procedures

A **standard operating procedure** (SOP) is a written list of steps for one task, so that someone who has never done it can do it, and two people get the same result. These are for a data officer at another organisation who processes LADCP casts with the `ldeo-ix` command. Each one says who does it, when, what the finished job looks like, what you need first, the numbered steps with the output to expect, and what to do when something goes wrong.

You do not need to have seen this project before. Where a term is new, the procedure explains it the first time.

## The procedures

| Procedure | Who | When | Time it takes |
|---|---|---|---|
| [Install the package and build the image](install.md) | Whoever sets up the processing machine | Once per machine | About 15 minutes of your time, plus the first image build (several minutes, not timed on a clean machine) |
| [Prepare your data and check it](prepare-your-data.md) | The data officer for the cruise | Before the first run, and for each cast you add | 15 to 30 minutes for the first cast, about 5 for each later one |
| [Convert the CTD and shipboard ADCP data](convert-ctd-and-sadcp.md) | The same person | To find the CTD column numbers, or to use your own converted files | A few seconds per conversion, 10 to 15 minutes the first time |
| [Process one cast](process-a-cast.md) | The same person | When the check passes | 3.5 to 4.5 minutes per cast |
| [Check the results of a cast](check-the-results.md) | An oceanographer or experienced data officer | After every run, before anyone uses a cast | About 20 minutes per cast at first (an estimate) |
| [Process a whole cruise](process-a-cruise.md) | The data officer for the cruise | When many casts are ready, or the cruise is reprocessed | Per-cast time multiplied by the number of casts |

Six more procedures (use the web form, update the image, change the upstream version, troubleshoot, roll back and uninstall, release) are added in the same folder.

Do them in the order of the table the first time.

## The template every procedure follows

Every procedure is a file in this folder that starts with a title line `# SOP: <name>` and has exactly these seven headings, in this order. A test in the repository checks it.

| Heading | What goes under it |
|---|---|
| `## Who does this` | The role, and what the person needs to be able to do. |
| `## When` | The occasion, and how long it takes. |
| `## What done looks like` | What you can see when the job is finished, so you know to stop. |
| `## Before you start` | What must already be in place, and terms explained. |
| `## Steps` | Numbered. One action per number: one command or one click, with the output to expect directly under it. |
| `## If something goes wrong` | A table of the real messages the tools print, each with its cause and what to do. |
| `## Related` | Links to the documents and procedures next to this one. |

## Rules for these procedures

- **Every procedure is tried once, step by step, as written, on a clean machine, before each release.** Where a step does not work, or its output differs from what is written, the procedure is corrected, not the person.
- **The repository is the master.** If the procedures are copied into a wiki, a document system or an intranet page, the copy is made from these files, and a correction is made here and copied again, not made in the copy.
- Every `ldeo-ix` command and flag a procedure names exists; a test in the repository fails otherwise.
- Output quoted in a step was seen from a real run. Your numbers will differ (image ids, times, sizes); the shape should not.

## Related

- [README](../../README.md): what the package is, what it is not, and the licence position.
- [Quickstart](../quickstart.md): the public example, step by step.
- [Adapters](../adapters.md), [vessel data preparation](../vessel-data-preparation.md) and [products](../products.md): the reference documents the procedures point to.
