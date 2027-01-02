// Task #958: the five questions under the new Alerts page (the developer pack), shown in place of the old page's set while the feature is open to the member.
import type { PageFaq } from "../content/pageFaqs";
export const ALERTS2_FAQ: PageFaq = {
  id: "alerts-v2", title: "Alerts", section: "Your workspace", routes: ["/alerts"],
  items: [
    { q: "How do I add an alert?", a: "Tap Add alert. Choose what it is for, which alert, how often, and where you want it." },
    { q: "What is the difference between WhatsApp, Dashboard and Community?", a: "WhatsApp messages are only for you, about your own stocks and funds. Dashboard alerts show inside FinLit. The Community is one WhatsApp group where everyone gets the same market post." },
    { q: "What if many of my stocks move on the same day?", a: "You get one message with all their names, not one for each stock." },
    { q: "What happens when my WhatsApp limit is used?", a: "We tell you at 80% and at 100%. After that, alerts stay on your dashboard until the next month." },
    { q: "How do I stop?", a: "Switch off any alert, pause everything in Settings, or reply STOP on WhatsApp." },
  ],
};
