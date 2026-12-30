// The card form's own checks. The numbers stay in this browser tab: they are given to the payment company's script and to nothing else.
export type Card = { number: string; name: string; expiry: string; cvv: string };
export const EMPTY: Card = { number: "", name: "", expiry: "", cvv: "" };
export const digits = (s: string) => s.replace(/\D/g, "");

export type Brand = "Visa" | "Mastercard" | "RuPay" | "American Express" | "Diners Club" | null;
export function brandOf(number: string): Brand {
  const n = digits(number);
  if (/^3[47]/.test(n)) return "American Express";
  if (/^(36|38|39|30[0-5])/.test(n)) return "Diners Club";
  if (/^(60|65|81|82|508)/.test(n)) return "RuPay";
  if (/^4/.test(n)) return "Visa";
  if (/^(5[1-5]|2(22[1-9]|2[3-9]|[3-6]|7[01]|720))/.test(n)) return "Mastercard";
  return null;
}
const lengths = (b: Brand): number[] => (b === "American Express" ? [15] : b === "Diners Club" ? [14] : b === "Visa" ? [13, 16, 19] : b ? [16] : [13, 14, 15, 16, 17, 18, 19]);
export const maxDigits = (n: string) => Math.max(...lengths(brandOf(n)));
export const cvvLength = (n: string) => (brandOf(n) === "American Express" ? 4 : 3);

export function formatNumber(raw: string): string {
  const n = digits(raw).slice(0, maxDigits(raw)), b = brandOf(n);
  if (b === "American Express" || b === "Diners Club") return [n.slice(0, 4), n.slice(4, 10), n.slice(10)].filter(Boolean).join(" ");
  return n.replace(/(\d{4})(?=\d)/g, "$1 ");
}
/** "1" waits, "7" reads "07 / ", "1229" and "12/2029" read "12 / 29". `was` lets the slash be deleted. */
export function formatExpiry(raw: string, was = ""): string {
  let n = digits(raw);
  if (/^[2-9]/.test(n)) n = "0" + n;
  if (n.length === 6 && n.slice(2, 4) === "20") n = n.slice(0, 2) + n.slice(4);
  n = n.slice(0, 4);
  if (n.length < 2 || (n.length === 2 && raw.length < was.length)) return n;
  return `${n.slice(0, 2)} / ${n.slice(2)}`;
}
export function luhn(number: string): boolean {
  let sum = 0;
  [...digits(number)].reverse().forEach((c, i) => { const d = Number(c) * (i % 2 ? 2 : 1); sum += d > 9 ? d - 9 : d; });
  return sum % 10 === 0;
}
export type CardErrors = Partial<Record<keyof Card, string>>;
export function cardErrors(c: Card, today = new Date()): CardErrors {
  const e: CardErrors = {}, n = digits(c.number), x = digits(c.expiry);
  if (!n) e.number = "Enter your card number.";
  else if (!lengths(brandOf(n)).includes(n.length) || !luhn(n)) e.number = "This card number is not right. Please check it.";
  const month = Number(x.slice(0, 2)), year = 2000 + Number(x.slice(2));
  if (x.length !== 4 || month < 1 || month > 12) e.expiry = "Enter the month and year, like 08 / 29.";
  else if (year * 12 + month < today.getFullYear() * 12 + today.getMonth() + 1) e.expiry = "This card has expired.";
  if (digits(c.cvv).length !== cvvLength(n)) e.cvv = `Enter the ${cvvLength(n)}-digit CVV.`;
  if (c.name.trim().length < 2) e.name = "Enter the name on the card.";
  return e;
}
