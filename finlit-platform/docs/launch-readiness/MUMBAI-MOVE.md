# Moving the server from Sydney to Mumbai: the decision page

Task #670, launch pipeline L4, second half. Written 22 Dec 2026. **Nothing here has been started, bought or changed.** The owner has not decided, and there is no budget now. "Measured" and "source" are marked; anything called an estimate is one.

## The decision

**Recommendation: yes to Mumbai at the same server size, but not now. Do it in the week the AWS account moves to the Paid plan, by mid-March 2027 at the latest.**

- That date is coming anyway. The account is on AWS's Free plan, and AWS closes such an account when its credits run out or the plan ends ([AWS](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html)). The credits were estimated to last until about late March 2027, and the plan ends on 27 April 2027 (`docs/AWS-DEPLOY.md` section 10).
- **If the date is missed,** the site goes down, but AWS keeps the content for 90 days. Moving to the Paid plan within those 90 days reopens the account; after that everything in it is deleted for good.
- **Moving to the Paid plan early loses no credits:** what is left is used on the next bills until it expires. AWS's own pages disagree on when that is (6 or 12 months after the account was opened), so read the date in the Billing console.
- **The move to the Paid plan cannot be undone,** and use beyond the credits is then charged ([AWS's questions and answers](https://aws.amazon.com/free/faqs/)).
- A server of the same size costs slightly less in Mumbai. The move itself costs about $16 to $20, once.
- Moving earlier is possible, but it uses up the credits about two weeks sooner.

The owner chooses: **(a)** as recommended, **(b)** now, from the credits, **(c)** stay in Sydney. With (c), only the logs part below is worth doing.

## What is gained, and what is lost

| | Sydney | Mumbai | |
|---|---|---|---|
| One round trip from India | about 200 ms | about 23 ms | **about 170 to 185 ms saved** on each trip to our server |
| One round trip from the US | about 185 ms | about 255 ms | **about 70 ms lost** |

Measured 22 Dec 2026, about 18:30 UTC, to AWS's own address in each region: medians of 40 test points in India (two runs, 27 to 29 cities) and 30 in the US (one run), through [Globalping](https://globalping.io). Our own pages were not measured from India.

- **Members in India** gain most on what Cloudflare cannot keep: signed-in pages, searches, FinLit AI and every figure loaded after the page opens. A page that asks several times in a row gains several times.
- **Google's crawler** works mostly from the US, so it gets each page about 70 ms later. Keeping public pages at Cloudflare (#673) covers part of that, and gives signed-out visitors in India part of the gain without any move.
- **Backups in a second region**, which are missing today: the backup server stays in Sydney.
- **Not gained:** memory. The same size keeps the same 2 GB and the same waiting jobs.

## Cost per month

| | Sydney now | Mumbai, same size (t3.small) | Mumbai, 4 GB (t3.medium) |
|---|---|---|---|
| Server | $19.27 | $16.35 | $32.70 |
| Disk, 40 GB | $3.84 | $3.65 | $3.65 |
| Public address | $3.65 | $3.65 | $3.65 |
| CPU credits | about $14.50 | about $14.50 | not known |
| **Total** | **about $41** | **about $38** | **$40 plus CPU credits** |

- **Prices:** AWS's public price list of 22 Dec 2026, on demand, 730 hours, before tax ([EC2](https://aws.amazon.com/ec2/pricing/on-demand/), [disk](https://aws.amazon.com/ebs/pricing/), [address](https://aws.amazon.com/vpc/pricing/)).
- **CPU credits:** the bill of 1 to 14 Dec ($6.53) carried to a full month. The rate is the same in both regions.
- **The 4 GB size is refused on the Free plan.** It is a separate decision and is not needed for the move.
- **Once:** two servers for two weeks (about $11), copying about 40 GB between the regions (estimate; the disk holds about 28 GB) at $0.098 a GB (about $4) and a disk snapshot (about $1.50).

## The steps

Pages stay up throughout. **Saving is paused for about one to two minutes at the switch** (estimate; the rehearsal times it). A move with no pause at all would need two databases taking writes at once, which is not worth the risk here.

1. **Copy first.** A snapshot of the Sydney disk is copied to Mumbai and checked. It is also the first backup outside Sydney.
2. **Build Mumbai** with `bootstrap.sh` and `deploy.sh`: the same settings file, firewall rules (web from Cloudflare only) and commit as Sydney. Its jobs stay off, so nothing runs twice.
3. **Copy what is not in the database:** the NSE and sector folders, the scores export, the backups, the https certificates, the WhatsApp session, and the team workspace, which runs on the same server.
4. **Keep the database in step.** Mumbai follows Sydney as a live copy over an encrypted link ([TimescaleDB's streaming replication](https://www.tigerdata.com/docs/self-hosted/latest/replication-and-ha/configure-replication)). The database was 6.7 GB on 22 Dec.
5. **Rehearse for a week** on a second copy, never the live one: time the switch, compare row counts, open the main pages, and **call every data source once from the new address**.
6. **Switch in the quiet gap** (21:30 to 23:00 IST, no long job running): pause deploys, stop new saves in Sydney, wait until Mumbai has the last one, make Mumbai the main database, then point Cloudflare at it. Visitors' own DNS does not change, because they always reach Cloudflare. Sydney passes on any request that still arrives.
7. **Start the jobs in Mumbai**, and check `/api/health`, `/status`, a sign-in, a save and the first job runs.
8. **Sydney stays one week as the fallback**, now following Mumbai, so going back loses nothing.
9. **After the week:** a last backup with a matching checksum in both places, then the owner approves switching Sydney off. The privacy notice, which names Sydney, changes with the move.

## Logs for 180 days, in India

- CERT-In's rule of 28 April 2022 asks for 180 days of system logs, kept in India. Its own FAQ (question 35) says logs may also be stored outside India if they can be produced in a reasonable time; question 36 says records of **financial transactions** must be kept in India ([FAQ, May 2022](https://www.cert-in.org.in/PDF/FAQs_on_CyberSecurityDirections_May2022.pdf)). The FAQ explains the rule and does not replace it, so a lawyer should confirm.
- Today the containers keep three files of 10 MB each, a few days. **This gap is the same in either region.**
- **It does not need the move.** Compressed logs can go every night to private storage in AWS Mumbai and be deleted after 180 days. Storage is $0.025 a GB a month; the size of our logs is not measured yet. Logs hold visitors' addresses, so access is limited and the privacy notice says so. It should be done before payments start.

## What could go wrong, and the way back

| Risk | What we do | Way back |
|---|---|---|
| A data source refuses the new address, as some refuse Sydney's today | Step 5 calls each one before the switch; the Cloudflare relay is there for those | Do not switch |
| A saved change is lost at the switch | Saves stop first, and Mumbai must confirm the last one | Sydney is untouched until then: open it again |
| Something fails after the switch | Sydney follows Mumbai for a week | The same switch in reverse, about the same pause |
| Both databases take saves at once | Sydney is locked for saves before Mumbai opens | Stop, compare, and decide before going on |
| A list of allowed addresses is forgotten (MongoDB Atlas, the backup server) | Both addresses are allowed for the whole period | Add the address |
| The 2 GB server runs short while copying | Copy at low priority, outside the job hours | Stop the copy; the site is not affected |
| The Free plan does not allow a second server or the region | Checked in the console before step 1 (not confirmed in AWS's documents) | Wait for the Paid plan |

## How long it takes (estimates)

About **three weeks from start to finish**: two or three days to build and copy, one week of rehearsal, one evening for the switch, one week with Sydney as the fallback. The owner's part is about two hours in all: the AWS steps, one at a time with a screenshot each, being there on the switch evening, and the approval at the end.

## Before starting

- [ ] The owner chooses (a), (b) or (c), and the week
- [ ] The Paid plan is on, or the Free plan's limits are checked in the console
- [ ] A backup has been restored once as a test (still open in L1)
- [ ] Written and tested first: the database copy, the switch and the switch back
