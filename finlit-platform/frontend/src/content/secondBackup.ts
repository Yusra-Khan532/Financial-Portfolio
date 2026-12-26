/** Task #667: the place of the second copy of our database backups, as the privacy notice names it (pages/Legal.tsx).
 *  null: there is no such copy, and the notice does not mention one. The upload (deploy/aws/backup-region.sh) is switched on only after this is filled in and live.
 *  The same line is in backend/finlit/seo_pages.py (SECOND_COPY, the text for crawlers); backend/tests/test_privacy_hosting_700.py keeps the two equal. */
export type SecondCopy = { by: string; where: string; days: number };

// >>> FILL IN once the owner has chosen, for example: { by: "Provider Ltd", where: "City, Country", days: 35 }  (days: when the bucket's own rule deletes a copy)
export const SECOND_COPY: SecondCopy | null = null;

/** The sentences the notice adds to "Who sees it" and to "Where it is stored"; both empty while there is no second copy. */
export const secondCopyText = (c: SecondCopy | null): { who: string; where: string } => !c ? { who: "", where: "" } : {
  who: ` A copy of our database backups is also kept by ${c.by}.`,
  where: ` Once a day, one backup copy is also sent, over an encrypted connection, to storage run by ${c.by} in ${c.where}, and deleted there after ${c.days} days.`,
};
