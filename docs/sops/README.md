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
| [Use the web form](use-the-web-form.md) | Someone learning, or with one cast to do by hand | When you want to try a cast without writing `cruise.yaml` (not for real work) | 10 seconds to start; 10 to 15 minutes to fill in a cast (an estimate); about 4 minutes to process the file it writes |
| [Update the package and the image](update-the-image.md) | Whoever looks after the processing machine | When a new version of this repository is published, between casts | About 10 minutes, plus the example test (4 minutes) and one run of each cast you compare |
| [Change the upstream LDEO_IX version](change-the-upstream-version.md) | The maintainer | When the LDEO_IX authors publish a new release | A few seconds to try the build; half an hour to a day to remake the patches; 4 minutes for each cast you compare |
| [Troubleshoot a failed check, run or build](troubleshoot.md) | Whoever ran the command that failed | When a command prints `error:`, a cast is `FAILED`, or a profile looks wrong | 5 to 15 minutes, and about 5 more to collect what a maintainer needs |
| [Roll back to an earlier image, and remove what you no longer need](rollback-and-uninstall.md) | Whoever looks after the processing machine | When a new image is not accepted, or when a cruise or the installation is finished | About 5 minutes for each part, plus 4 minutes to process a cast again |
| [Release a new version](release.md) | The maintainer | Before every release | About 10 minutes of tests and 5 for the tarball, plus half a day to a day to walk through every procedure (an estimate) |

Do the first six in the order of the table the first time. The other six are for the occasions their "When" line names; the last two ("Change the upstream version" and "Release") are for the maintainers.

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
