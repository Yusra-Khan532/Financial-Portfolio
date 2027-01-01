import { useState } from "react";
import { PageHeader } from "../components/PageHeader";
import { Icon } from "../lib/icons";
import { useDocTitle } from "../lib/title";
import { EXTENSION, canInstallExtension, extensionOutdated, installTarget, useExtensionInstalled } from "../lib/extension";
import "../styles/extension.css";

const TERMS = ["EBITDA", "Return on equity", "Debt to equity", "Reliance Industries", "HDFC Bank"];

/** What the extension does, in four short lines: fills the first box of the page beside the example card. */
function WhatYouGet() {
  const rows: [string, string, string][] = [
    ["book", "Any term, in plain words", "Meaning, formula and why it matters, for every term in the FinLit glossary."],
    ["bars", "A company's score at a glance", "FinLit Prism on a plan that has it (Gold), market value, PE, ROE, Debt/Equity."],
    ["search", "One click, any page", "Green button by your selection, right-click, or Alt+Shift+F."],
    ["lock", "Only what you select", "It never reads the rest of the page."],
  ];
  return <ul className="ext-gets" aria-label="What the extension does">{rows.map(([i, t, d]) => <li key={t}><span className="ext-gi" aria-hidden="true"><Icon name={i} /></span><span><b>{t}</b>{d}</span></li>)}</ul>;
}

/** An older copy is installed: how to get the store's version now. A page cannot open chrome://extensions, so the address is copied. The last step is for a copy
 *  loaded by hand from a folder, which the browser never updates, and for two copies side by side. */
function UpdateSteps() {
  const [copied, setCopied] = useState(false);
  const copy = () => { navigator.clipboard?.writeText("chrome://extensions").then(() => setCopied(true), () => setCopied(false)); };
  return (
    <>
      <p>Your browser updates extensions by itself, usually within a few hours. To update now:</p>
      <ol className="ext-upd">
        <li>Open <span className="ext-code">chrome://extensions <button type="button" onClick={copy} aria-label="Copy the address chrome://extensions">{copied ? "Copied" : "Copy"}</button></span> in a new tab.</li>
        <li>Turn on <b>Developer mode</b> (top right) and press <b>Update</b>.</li>
        <li>Come back and reload this page.</li>
      </ol>
      <p>Still on the old version, or FinLit is listed twice? Remove the old copy there, then add FinLit again from the Chrome Web Store.</p>
    </>
  );
}

/** What the card looks like, with example figures (it is a picture of the extension, not live data). Task #631 BE1: the company is a made-up one,
 *  "Example Industries Ltd", so made-up figures are never read as a real company's (it showed Reliance at 78 Healthy while its report said 58 Average). Task #283: the company score is FinLit Prism, FinLit's
 *  only company score, on a plan that has it; other plans see the key figures and "FinLit Prism · see plans". */
function Preview() {
  const label = "Prism Fundamental 78 out of 100, Healthy, with its four parts";
  return (
    <div className="ext-pv">
      <div className="ext-demo" role="img" aria-label={`Example of the FinLit card for a made-up company, Example Industries: ${label}, and key figures`}>
        <div className="eh"><Icon name="bars" />FinLit Ventures</div>
        <div className="eb">
          <h4>Example Industries Ltd</h4><small>EXAMPLE · Industrials · Made-up company and figures</small>
          <div className="ep">
            <div className="ephd"><b>Prism Fundamental</b><span><strong>78</strong> <small>/100</small><i>Healthy</i></span></div>
            <div className="eb2">
              {([["Growth & Profitability", 84], ["Valuation", 61], ["Quality", 79], ["Safety index", 72]] as const).map(([k, v]) => <div key={k}><span>{k} {v}/100</span><i><u style={{ width: `${v}%` }} /></i></div>)}
            </div>
            <small className="epn">The card shows FinLit Prism and its four parts on a plan that has it (Gold); other plans see the key figures.</small>
          </div>
          <div className="ef"><div><small>MCap</small><b>₹1.2 L Cr</b></div><div><small>PE</small><b>26.4</b></div><div><small>ROE</small><b>9.8%</b></div><div><small>Debt/Equity</small><b>0.41</b></div></div>
          <span className="eo">Open full analysis on FinLit</span>
        </div>
        <div className="ex">Describes; not a recommendation. Information only, not investment advice.</div>
      </div>
    </div>
  );
}

export function BrowserExtensionPage() {
  useDocTitle("Browser extension", "Select any financial term or listed company on any web page and see its FinLit meaning or its Prism Fundamental score (Gold) in a small card, without leaving the page. Free.");
  const installed = useExtensionInstalled();
  const old = extensionOutdated(installed);
  const can = canInstallExtension();
  const target = installTarget();
  // One click from the Chrome Web Store: no download, no unzipping, no Developer mode (the manual install steps are gone).
  const Get = <a className="btn primary lg" href={target.external ? target.href : EXTENSION.chromeStoreUrl} target="_blank" rel="noopener noreferrer"><Icon name="arrow" /> {target.external ? target.label : "Add to Chrome"}</a>;
  // With the extension installed the store button stays: it is where the person sees the published version, adds it again or removes it.
  const Store = <a className={old ? "btn primary lg" : "btn lg"} href={target.external ? target.href : EXTENSION.chromeStoreUrl} target="_blank" rel="noopener noreferrer"><Icon name="arrow" /> Open in Chrome Web Store</a>;

  return (
    <>
      <PageHeader wrap title="Browser extension" art="report" learn={false} links={["/glossary"]}
        description="Select a term or company on any web page to see a FinLit card. Free; it reads only your selection." />
      <div className="wrap ext">
        <div className="ext-hero">
          <section className="ext-card" aria-labelledby="ext-get">
            {installed && old ? (
              <>
                <span className="ext-badge ext-old">Installed · Version {installed} · {EXTENSION.storeVersion} is available</span>
                <h2 id="ext-get">Update FinLit to version {EXTENSION.storeVersion}</h2>
                <UpdateSteps />
                <div className="ext-btns">{Store}</div>
              </>
            ) : installed ? (
              <>
                <span className="ext-badge ok"><Icon name="check" /> Installed · Version {installed}</span>
                <h2 id="ext-get">You're all set</h2>
                <p>Select a word or a company name below, or on any page you read, then press the small green FinLit button that appears beside your selection. You can also right-click and choose <b>Look up on FinLit</b>, or press <b>Alt+Shift+F</b>.</p>
                <WhatYouGet />
                <div className="ext-btns">{Store}</div>
              </>
            ) : !can ? (
              <>
                <span className="ext-badge">Chrome, Edge, Brave and other Chromium browsers</span>
                <h2 id="ext-get">Open this page in Chrome or Edge on a computer</h2>
                <p>The FinLit extension runs in desktop Chromium browsers. Phones and Firefox or Safari cannot install it yet.</p>
                <WhatYouGet />
              </>
            ) : (
              <>
                <span className="ext-badge">Free · One click from the Chrome Web Store</span>
                <h2 id="ext-get">Add FinLit to your browser</h2>
                <p>Understand any term and see any company's FinLit score wherever you read: news sites, research notes, blogs. No copying and pasting, no switching tabs.</p>
                <WhatYouGet />
                <div className="ext-btns">{Get}</div>
                <p className="ext-fine">Opens the Chrome Web Store: press <b>Add to Chrome</b>, then <b>Add extension</b>. In Edge, allow extensions from other stores when it asks.</p>
              </>
            )}
          </section>
          <Preview />
        </div>

        <section className="ext-card" aria-labelledby="ext-try">
          <h2 id="ext-try">Try it here</h2>
          <p>With the extension installed, drag across any highlighted word below and press the green button.</p>
          <p className="ext-try">Analysts compare <mark>{TERMS[0]}</mark> and <mark>{TERMS[1]}</mark> before they look at <mark>{TERMS[2]}</mark>. Headlines about <mark>{TERMS[3]}</mark> or <mark>{TERMS[4]}</mark> are where the company card helps most.</p>
        </section>

        <div className="ext-three">
          <section className="ext-card"><h3>Terms in plain words</h3><p>Select any term in the FinLit glossary and see what it means, the formula and why it matters. No internet request is made for this.</p></section>
          <section className="ext-card"><h3>A company's score at a glance</h3><p>Select a listed company's name or ticker to see its Prism Fundamental score with its four parts, on a plan that has it (Gold). Plus market value, PE, ROE and debt to equity, then open the full analysis on FinLit.</p></section>
          <section className="ext-card"><h3>Private by design</h3><p>It acts only on text you select. It never reads the page or what is around your selection, and the words you select stay in your browser.</p></section>
        </div>

        <section className="ext-card ext-faq" aria-labelledby="ext-faq">
          <h2 id="ext-faq">Questions</h2>
          <details><summary>Is it free?</summary><ul className="pfq-pts"><li>Yes. The company score follows your FinLit plan, exactly as on the website: FinLit Prism, on a plan that has it (Gold).</li><li>Sign in to FinLit in the same browser to see it.</li><li>Terms are free for everyone.</li></ul></details>
          <details><summary>Why does it ask to run on all websites?</summary><ul className="pfq-pts"><li>So the green button can appear beside text you select on any site.</li><li>It does nothing until you select something, and it never reads the rest of the page.</li><li>You can turn it off for one site or everywhere from the toolbar icon.</li></ul></details>
          <details><summary>What does it send to FinLit?</summary><ul className="pfq-pts"><li>Your selected words are never sent.</li><li>When it recognises a listed company and you open its card, it asks FinLit for that one company by its stock symbol.</li><li>If you are signed in to FinLit in the same browser, the request carries your session so the card shows what your plan allows.</li></ul></details>
          <details><summary>How do I remove it?</summary><p>Right-click the FinLit icon in the toolbar and choose <b>Remove from Chrome</b>, or open <span className="ext-code">chrome://extensions</span>, find FinLit Ventures and press Remove.</p></details>
          <details><summary>Is this advice?</summary><ul className="pfq-pts"><li>No. The card describes a company's financial health from its filings and prices.</li><li>Information only, not investment advice.</li></ul></details>
        </section>
        <section className="ext-card" id="privacy" aria-labelledby="ext-priv">
          <h2 id="ext-priv">Privacy of the FinLit browser extension</h2>
          <p><b>What it reads.</b> Only the words you select on a page, at the moment you select them. It does not read the page, the article around your selection, images, forms, passwords, other sites' cookies or your browsing history. Selections inside text boxes are ignored.</p>
          <p><b>What it sends.</b> Your selected words are never sent anywhere: they are looked up on lists kept inside the extension (the FinLit glossary and the public list of company names). When a listed company is recognised and you open its card, the extension asks finlitventures.com for that one company by its stock symbol. If you are signed in to FinLit in the same browser, that request carries your FinLit session so the card shows what your plan allows; if not, you see the free view.</p>
          <p><b>What it stores.</b> On your device only: which FinLit address you use (finlitventures.com, www or app, noted when you visit FinLit so the card can use your sign-in), your two switches (on or off, and the sites you turned it off on), the public company list (refreshed at most once a day) and, for ten minutes, the cards you opened.</p>
          <p><b>What it does not do.</b> No tracking, no analytics, no advertising, no data sold or shared, and no remote code: everything it runs ships inside the extension. Turn it off for everything or for one site from the toolbar icon, or remove it at any time.</p>
        </section>
        <p className="ext-fine">Describes the company's financial health from its filings and prices; not a recommendation. Information only, not investment advice.</p>
      </div>
    </>
  );
}
