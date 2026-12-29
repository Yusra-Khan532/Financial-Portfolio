"""The owner's ask (24 Dec 2026): FinLit AI explains, not only states a figure. With no model, a data answer's lines are composed into the agreed
shape (B3's answershape house format): the direct answer first (a held line, verbatim with its cite), then "1. What it means", "2. Context"
and "3. What to watch", each from held lines or a reason line when nothing is held; follow-ups apart. Nothing is invented: every figure
in a line the composer writes comes from a held line, with its sign; a line held is copied whole, cite and all; a reply whose lines say
only what was not held is left as it is; and with ASK_EXPLAIN off (the default) the text is byte-identical to today."""
import json
from pathlib import Path

import pytest

from finlit.ask import explain, ladder

CITE_FLOW = "(FinLit Learn: FPI and DII flows › Questions people ask › Did foreign investors buy or sell in November 2026? · 24 Dec 2026, finlitventures.com/learn/economy/fpi-and-dii-flows#faq)"
FLOWS = ["From FinLit Learn:",
         "- **Did foreign investors buy or sell in November 2026?** They bought a net ₹1,35,912 Cr on the exchanges. What about December? Net "
         "sellers of ₹1,253 Cr in 1–11 Dec; DIIs bought ₹25,696 Cr. " + CITE_FLOW,
         "- NSDL reports only the Utilities sector as a whole: FPIs sold a net ₹135 Cr from 16–30 Sep 2026 to 1–15 Dec 2026, buying in 1 "
         "fortnight and selling in 5. (FinLit Learn: Multi Utilities › Questions people ask › Are foreign investors buying the sector? · 24 Dec 2026, "
         "finlitventures.com/learn/sectors/utilities/other-utilities/multi-utilities?view=full#faq)"]
Q_FLOW = "How much did foreign investors (FIIs) buy or sell this month?"
CAGR = ["- RELIANCE EPS: FY21 ₹23.62, FY26 ₹32.40; compound annual growth (CAGR) of 6.5% a year over 5 years, worked as (32.4 ÷ 23.62)^(1/5) − 1 "
        "(in all 37.2%) (FinLit's financials, finlitventures.com/stocks/RELIANCE).",
        "- Basis: FinLit's per-share figures, already on today's share count after every later bonus and split; they are never adjusted again."]
Q_CAGR = "What is Reliance Industries' 5-year EPS CAGR from FY21 to FY26?"
NEUTRAL = ["From FinLit Learn:",
           "- **What is the neutral interest rate, and where do central banks think it is?** The neutral interest rate is the policy rate that "
           "neither speeds up nor slows the economy once inflation is at target. Fed officials' median long-run rate is 3.4% (December 2026 "
           "projections). (FinLit Learn: Central bank meetings and the neutral rate › Questions people ask › What is the neutral interest rate, "
           "and where do central banks think it is? · 24 Dec 2026, finlitventures.com/learn/economy/central-bank-meetings-and-neutral-rate#faq)",
           "- The neutral rate is the policy rate at which monetary policy neither pushes growth up nor holds it back once inflation is at target; "
           "it is estimated by models, never observed. (FinLit Learn: Central bank meetings and the neutral rate › What the neutral rate is · 24 Dec "
           "2026, finlitventures.com/learn/economy/central-bank-meetings-and-neutral-rate#what)",
           "- The US Federal Reserve's FOMC meets on 26–27 Jan 2027 and announces on 27 Jan. (FinLit Learn: Central bank meetings and the neutral "
           "rate › What to watch next · 24 Dec 2026, finlitventures.com/learn/economy/central-bank-meetings-and-neutral-rate#watch)"]
Q_NEUTRAL = "What is the neutral interest rate, and where do central banks think it is?"


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")


def sections(text):
    return [x for x in text.splitlines() if x[:3] in ("1. ", "2. ", "3. ")]


def test_off_by_default_nothing_changes(monkeypatch):
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    assert explain.compose(Q_FLOW, FLOWS) is None


def test_the_shape_with_the_answer_first_and_every_held_line_kept(on):
    got = explain.compose(Q_FLOW, FLOWS)
    assert got is not None
    text = "\n".join(got["lines"])
    assert got["lines"][0] == FLOWS[1]                            # the direct answer first, verbatim with its cite (no "From FinLit Learn:" before it)
    assert "From FinLit Learn:" not in got["lines"][:2]
    assert sections(text) == ["1. What it means", "2. Context"]   # no dated thing to watch is held: no "What to watch" at all
    assert FLOWS[2] in got["lines"]                               # every held fact line is still there, verbatim
    assert "sold more" in text                                    # net sellers, read in plain words, with the held sign


def test_a_cagr_line_reads_as_its_total_and_its_yearly_rate(on):
    got = explain.compose(Q_CAGR, CAGR)
    meaning = got["parts"]["meaning"][0]
    assert "37.2%" in meaning and "6.5%" in meaning and "5 years" in meaning
    assert explain.figures_not_held(meaning, CAGR) == []


def test_a_held_explainer_and_a_held_watch_line_are_used_verbatim(on):
    got = explain.compose(Q_NEUTRAL, NEUTRAL)
    assert got["parts"]["meaning"] == [NEUTRAL[2][2:]]
    assert got["parts"]["watch"] == [NEUTRAL[3][2:]]


def test_an_empty_watch_is_left_out(on):
    # (a part with nothing held as one reason line, said once: test_c below)
    got = explain.compose(Q_CAGR, CAGR)
    assert got["parts"]["watch"] == [] and "watch" not in got["parts"]["missing"]          # optional in the shape: no filler line
    assert not any("What to watch" in x or "No dated event" in x for x in got["lines"])


def test_no_qualifying_answer_line_leaves_the_text_alone(on):
    headers = ["- From FinLit's index prices (closes to 23 Dec 2026); they describe the latest levels:",
               "- FinLit could not read the index and USD/INR series right now, so this is not worked out; nothing is guessed. Ask again in a few minutes."]
    assert explain.compose("What is the Nifty at?", headers) is None


def test_the_answer_line_skips_headers_and_not_held_lines(on):
    lines = ["- From FinLit's index prices (closes to 23 Dec 2026); they describe the latest levels:",
             "- Nifty 50: 25,526.00 on 23 Dec (+0.24% on the day) (FinLit's index prices, finlitventures.com/markets)."]
    got = explain.compose("What is the Nifty at?", lines)
    assert got["lines"][:2] == lines                             # the header and its point stay together, in order, as the answer
    assert got["parts"]["lead"] == lines[1][2:]


@pytest.mark.parametrize("sentence, held, bad", [
    ("That is 37.2% in all over 5 years.", CAGR, []),
    ("That is 38% in all over 5 years.", CAGR, ["38%"]),
    ("Foreign investors sold ₹9,999 Cr.", FLOWS, ["₹9,999 Cr"]),
])
def test_the_figure_check(sentence, held, bad):
    assert explain.figures_not_held(sentence, held) == bad


def test_a_figure_check_miss_leaves_the_text_alone(on, monkeypatch):
    monkeypatch.setattr(explain, "_meaning_of", lambda answer, others: (["Profit rose 99.9% in the year."], None))
    assert explain.compose(Q_CAGR, CAGR) is None


def test_no_cause_words_unless_held(on, monkeypatch):
    monkeypatch.setattr(explain, "_meaning_of", lambda answer, others: (["They sold because of the rupee."], None))
    assert explain.compose(Q_FLOW, FLOWS) is None


def test_follow_ups_are_describe_only(on):
    got = explain.compose(Q_FLOW, FLOWS)
    for q in got["followups"]:
        assert not explain.JUDGEMENT.search(q), q


def test_the_sign_must_match_the_held_line():
    held = ["- The Nifty 50 fell 0.4% on 23 Dec (FinLit's index prices, finlitventures.com/markets)."]
    assert explain.figures_not_held("The Nifty fell 0.4% that day.", held) == []
    assert explain.figures_not_held("The Nifty rose 0.4% that day.", held) == ["0.4%"]
    assert explain.figures_not_held("The Nifty was down 0.4% that day.", held) == []


def test_a_list_answer_keeps_its_header_and_every_point_in_order(on):
    lines = ["- Who owns RELIANCE, from its shareholding filing for the quarter to Jun 2026 (FinLit's ownership records, finlitventures.com/stocks/RELIANCE#ownership); changes are against Jun 2025:",
             "- Promoters: 50.48% of shares (+0.41 percentage points in a year).",
             "- Foreign institutions: 17.20% of shares (-2.01 percentage points in a year).",
             "", "- Price: ₹1,184 (-1.21% on the day), as of 2026-09-29 (FinLit's RELIANCE company page, finlitventures.com/stocks/RELIANCE)"]
    got = explain.compose("Who owns Reliance?", lines)
    assert got["lines"][:3] == lines[:3]
    context = next(i for i, x in enumerate(got["lines"]) if x.endswith(". Context"))      # numbered as printed: no meaning held, so it is 1
    assert got["lines"].index(lines[4]) > context


def test_a_note_or_source_line_in_a_block_is_never_dropped(on):
    lines = ["- FinLit's shareholding screen of the NIFTY 50, Jun 2026 to Sep 2026:",
             "- HDFCBANK Ltd (HDFCBANK): FII/FPI 41.83% → 39.40% (−2.43 pts)",
             "Not applied: Mutual funds rose more than 1 pt (no fund holding is filed separately).",
             "Source: Each company's quarterly shareholding filing.",
             "", "From FinLit Learn:", "- The Nifty 50 is weighted by free-float market value (FinLit Learn: Nifty 50 › What it is · 24 Dec 2026, finlitventures.com/learn/indices/nifty-50#what)"]
    got = explain.compose("Which Nifty 50 stocks saw FII ownership fall?", lines)
    for x in lines:
        if x.strip() and x != "From FinLit Learn:":
            assert x in got["lines"], x


def test_a_plain_sentence_from_the_answers_own_document_reads_it(on):
    lines = ["From FinLit Learn:",
             "- **How often does the market fall 10% or more in a year?** In 3 of the 5 years: 2022 (-16.5%), 2024 (-10.9%) and 2026 (-15.6%). "
             "(FinLit Learn: How often the market falls 10% or more › Questions people ask › How often does the market fall 10% or more in a year? · 24 Dec 2026, finlitventures.com/learn/economy/x#faq)",
             "- A count over five years shows what happened in those years only; it says nothing about how often falls will come. "
             "(FinLit Learn: How often the market falls 10% or more › How the counts were made · 24 Dec 2026, finlitventures.com/learn/economy/x#read2)"]
    got = explain.compose("How often does the market fall 10% or more in a year?", lines)
    m = got["parts"]["meaning"][0]
    assert m.startswith("A count over five years shows what happened in those years only") and "(FinLit Learn: How often the market falls" in m
    assert m == lines[2][2:]                                      # the whole piece, verbatim, cite and all
    assert "\n".join(got["lines"]).count("A count over five years") == 1     # said once: moved, never repeated
    assert lines[1] in got["lines"] and lines[2] in got["lines"]  # every held line still there, word for word


# ------------------------------------------------------------------ the coordinator's filters (24 Dec 2026): the shape makes whatever is in it look authoritative
GDPNOW = ["From FinLit Learn:",
          "- **What does the Atlanta Fed GDPNow estimate say for this quarter?** The Atlanta Fed's GDPNow estimate for this quarter is 0.8% US real "
          "GDP growth at an annual rate, as of 23 Dec 2026. (FinLit Learn: The Atlanta Fed's GDPNow › Questions people ask › What does the Atlanta Fed "
          "GDPNow estimate say for this quarter? · 24 Dec 2026, finlitventures.com/learn/economy/atlanta-fed-gdpnow#faq)",
          "- GDPNow is a Nowcast: a model that adds up GDP's parts from the month's data as they are released, with no judgment added. (FinLit Learn: "
          "The Atlanta Fed's GDPNow › What GDPNow is · 24 Dec 2026, finlitventures.com/learn/economy/atlanta-fed-gdpnow#what)",
          "- Atlanta Electricals makes power and distribution transformers for utilities. Worth ₹ 10,349 Cr on 20 Dec 2026. (FinLit Learn: Heavy "
          "Electrical Equipment › Company snapshots › Atlanta Electricals · 24 Dec 2026, finlitventures.com/learn/sectors/capital-goods/x#cos)"]
Q_GDPNOW = "What does the Atlanta Fed GDPNow estimate say for this quarter?"


def test_b_a_context_line_on_another_subject_is_left_out(on):
    got = explain.compose(Q_GDPNOW, GDPNOW)
    text = "\n".join(got["lines"])
    assert "Atlanta Electricals" not in text
    assert got["parts"]["context"] == [] and got["parts"]["missing"]["context"].startswith("No ")


GST = ["- Gross collections were about ₹2.31 lakh Cr in October (+22.9%). (FinLit Learn: GST collections › History · 24 Dec 2026, "
       "finlitventures.com/learn/economy/gst-collections#hist)",
       "", "- From the official monthly releases FinLit keeps, as published (each with its release); they describe the economy, not where it goes next:",
       "- GST collections, gross: FinLit's official monthly data holds no figure yet (not read yet); nothing is guessed.",
       "- GST collections, net: FinLit's official monthly data holds no figure yet (not read yet); nothing is guessed."]


def test_c_not_yet_stored_lines_are_left_out_and_the_reason_is_said_once(on):
    got = explain.compose("How much GST did the government collect last month?", GST)
    text = "\n".join(got["lines"])
    assert "holds no figure yet" not in text and "From the official monthly releases" not in text
    # the reason is kept for the page and the graders, never printed (the coordinator, 27 Dec 2026: no line about what FinLit holds beside;
    # an empty section is left out, sealed set 4, F)
    assert "is held beside" not in text and "No earlier period, peer or driver is held" not in text
    assert got["parts"]["missing"]["context"].startswith("No earlier period, peer or driver is held")


def test_d_a_cut_piece_ends_at_a_sentence(on):
    lines = ["- **Is the US economy slowing?** The US figures point in different directions. Real GDP grew at an annual rate of 4.3% in Jul–Sep "
             "2026, but payrolls were essentially unchanged in November 2026 after September and… (FinLit Learn: The US economy › Questions people "
             "ask › Is the US economy slowing? · 24 Dec 2026, finlitventures.com/learn/economy/us#faq)"]
    got = explain.compose("Is the US economy slowing?", lines)
    lead = got["lines"][0]
    assert "…" not in lead and "after September and" not in lead
    assert lead.startswith("- **Is the US economy slowing?** The US figures point in different directions.")
    assert lead.endswith("(FinLit Learn: The US economy › Questions people ask › Is the US economy slowing? · 24 Dec 2026, finlitventures.com/learn/economy/us#faq)")


# the 623-bank regression of 85d994d1b (pass 200 -> 196): a trim must never cost the answer its figures, and a one-word name in the
# question ("the Nifty") is the subject as much as a whole one
RUPEE = ("- **How has the rupee done against the dollar, euro and yuan over 10 years?** It weakened against all three. From 16 Dec 2016 to 18 Dec "
         "2026 a dollar went from ₹67.82 to ₹92.31 (+36.1%), a euro from ₹70.91 to ₹98.71 (+39.2%) and a yuan from ₹9.75 to ₹13.77 (+41.3%); put "
         "the other way, the rupee lost 26.5%, 28.2% and 29.2% of its value against them, about 3.1%, 3.4% and… (FinLit Learn: The rupee against "
         "the dollar, euro and yuan over ten years › Questions people ask › How has the rupee done? · 24 Dec 2026, finlitventures.com/learn/economy/rupee#faq)")


def test_e_a_trim_ends_at_the_last_clause_and_keeps_the_figures():
    got = explain.trim_cut(RUPEE)
    assert "…" not in got and "put the other way" not in got
    assert "a yuan from ₹9.75 to ₹13.77 (+41.3%). (FinLit Learn: The rupee against" in got


def test_f_no_trim_when_the_kept_sentences_would_hold_no_figure():
    line = ("- The reforms ask every company, since 31 Mar 2023, to disclose its plans; the request was updated on 28 Apr 2026. By November 2026, "
            "94% of Prime Market companies (1,456) had disclosed (TSE,… (FinLit Learn: Japan › Questions people ask › Why? · 24 Dec 2026, "
            "finlitventures.com/learn/economy/japan#faq)")
    assert explain.trim_cut(line) == line


NIFTY = ["- Nifty 50's price return to its close of 22,888.95 on 19 Oct 2026, worked from FinLit's daily index closes (finlitventures.com/indices):",
         "- This year (from the 26,129.60 close of 2025-12-31): -12.40%.",
         "", "From FinLit Learn:",
         "- In the five years from 22 Dec 2021 to 22 Dec 2026, the Nifty 50 rose 50.2% over 1,231 trading days. (FinLit Learn: Missing the market's "
         "best days › Questions people ask › What if I miss the 10 best days? · 24 Dec 2026, finlitventures.com/learn/economy/best-days#faq)"]


def test_g_a_one_word_name_in_the_question_keeps_its_learn_lines(on):
    got = explain.compose("How much has the Nifty returned this year, and over 3, 5 and 10 years?", NIFTY)
    assert "the Nifty 50 rose 50.2%" in "\n".join(got["lines"])
    assert explain.off_subject(NIFTY[-1], "Where is the Sensex today?", "") is True


def test_h_a_shared_time_or_measure_word_is_not_a_shared_subject(on):
    # ECO-03 on the 623 bank: the company snapshot shares only "quarter" with the question, which every report uses
    snapshot = ("- Atlanta Electricals makes power and distribution transformers for utilities, renewable projects and industry. Worth ₹ 10,349 Cr "
                "on 20 Dec 2026. Its revenue was ₹748 Cr in Jan–Mar 2026, its largest quarter, against ₹390 Cr in Jul–Sep 2026. (FinLit Learn: "
                "Heavy Electrical Equipment › Company snapshots › Atlanta Electricals · 24 Dec 2026, finlitventures.com/learn/sectors/capital-goods/x#cos)")
    got = explain.compose(Q_GDPNOW, GDPNOW[:3] + [snapshot])
    assert "Atlanta Electricals" not in "\n".join(got["lines"])
    assert explain.off_subject(snapshot, "Which heavy electrical equipment companies make transformers?", "") is False


CAD = ["From FinLit Learn:",
       "- **What is India's current account deficit?** $19.2 bn, 2.0% of GDP, in Jul–Sep 2026. How was it financed? By FDI and other inflows; "
       "reserves rose $74.9 bn. (FinLit Learn: Current account › Questions people ask › What is India's current account deficit? · 24 Dec 2026, "
       "finlitventures.com/learn/economy/current-account#faq)",
       "- A deficit near 2% of GDP has usually been financed without strain. (FinLit Learn: Current account › How to read it · 24 Dec 2026, "
       "finlitventures.com/learn/economy/current-account#read)",
       "- India's current account deficit was $19.2 bn, 2.0% of GDP, in Jul–Sep 2026; reserves rose $74.9 bn on a balance-of-payments basis. "
       "(FinLit Learn: Current account › At a glance · 24 Dec 2026, finlitventures.com/learn/economy/current-account#glance)"]


def test_i_a_context_line_repeating_only_the_leads_figures_is_left_out(on):
    got = explain.compose("What is India's current account deficit as a share of GDP?", CAD)
    assert "At a glance" not in "\n".join(got["lines"])
    assert got["parts"]["context"] == []
    assert explain.repeats_lead(CAD[2], CAD[1]) is False          # one of the lead's figures, read in plain words: a meaning, not a repeat
    assert got["parts"]["meaning"] and "financed without strain" in got["parts"]["meaning"][0]
    assert explain.repeats_lead("- What a deficit means. (FinLit Learn: Current account › What it is · 24 Dec 2026, x#what)", CAD[1]) is False
    lead = "- Soaps fell to 5%; cement fell to 18%; colas rose to 40%. (FinLit Learn: GST rates › Rates on everyday items · 20 Dec 2026, x#rates)"
    explainer = "- GST has two main rates, 5% and 18%, and 40% on a few goods. (FinLit Learn: GST rates › What GST is · 20 Dec 2026, x#what)"
    assert explain.repeats_lead(explainer, lead) is False          # only a glance piece can repeat
    since = ("- GST has two main rates, 5% and 18%, with 40% on sin and luxury goods, since 22 Sep 2025. (FinLit Learn: GST rates › At a "
             "glance · 20 Dec 2026, x#glance)")
    assert explain.repeats_lead(since, lead) is False              # M6-27: the glance gives a year the lead does not: it adds


GLANCE = ("- The 10-year government bond yielded 7.34% on 4 Dec 2026, up from 6.55% a year earlier, as the repo rate rose to 6.00%. 10-year "
          "G-sec 7.34% 4 Dec · FBIL Repo rate 6.00% From 4 Dec 91-day T-bill 6.11% 4 Dec · Call money 5.69% Weighted average (FinLit Learn: "
          "Interest rates and bond yields › At a glance · 24 Dec 2026, finlitventures.com/learn/economy/interest-rates-and-bond-yields#glance)")


def test_j_a_glance_strip_run_together_is_left_off_at_the_sentence():
    got = explain.strip_glance(GLANCE)
    assert got.startswith("- The 10-year government bond yielded 7.34% on 4 Dec 2026, up from 6.55% a year earlier, as the repo rate rose to 6.00%. (FinLit Learn:")
    assert "G-sec" not in got and "·" not in got.split("(FinLit Learn")[0]
    assert explain.strip_glance(GLANCE.replace("#glance", "#hist")) == GLANCE.replace("#glance", "#hist")     # only a glance piece


REAL = json.load(open(Path(__file__).parent / "fixtures" / "ask_explain" / "real_glance.json", encoding="utf-8"))


def test_k_the_real_glance_lines_xim_03_and_bnd_01(on):
    # the 623-bank lines themselves: the rule is judged on the glance piece as shown (strip and cut tail left off), a one-"·" strip counts,
    # and a header whose only point was left out does not stand over the next block
    xim = explain.compose(REAL["XIM-03"]["question"], REAL["XIM-03"]["lines"])
    assert not any("At a glance" in x for x in xim["lines"]) and xim["parts"]["context"] == []
    bnd = explain.compose(REAL["BND-01"]["question"], REAL["BND-01"]["lines"])
    text = "\n".join(bnd["lines"])
    assert "Where it stands, from FinLit's world market screen" not in text and "holds no current" not in text
    assert "G-sec 7.34% 4 Dec ·" not in text
    assert ("- The 10-year government bond yielded 7.34% on 4 Dec 2026, up from 6.55% a year earlier, as the repo rate rose to 6.00%. "
            "(FinLit Learn: Interest rates and bond yields › At a glance") in text


def test_l_a_glance_pieces_plain_sentence_is_kept_as_its_meaning_without_the_strip(on):
    # REG-06 on the 623 bank: the glance piece's sentence is a plain reading; its strip (no "·") repeats the lead's counts
    got = explain.compose(REAL["REG-06"]["question"], REAL["REG-06"]["lines"])
    meaning = got["parts"]["meaning"]
    assert meaning and meaning[0].startswith("In India only SEBI-registered investment advisers and research analysts may give investment advice")
    assert "Registered investment advisers 1,119 SEBI list" not in "\n".join(got["lines"])
    lead = [x for x in got["lines"] if x.startswith("- Check it against SEBI's list")]
    assert lead and "1,119 investment advisers and 2,510 research analysts" in lead[0]          # the lead keeps its figures


def test_m_a_strip_holding_the_answers_only_figures_stays(on):
    # CTY-US-03 on the 623 bank: "7" and "30%" were only in the glance strip; leaving it off left the answer with no figure at all
    got = explain.compose(REAL["CTY-US-03"]["question"], REAL["CTY-US-03"]["lines"])
    text = "\n".join(got["lines"])
    assert "Example weight 30%" in text and "Companies 7" in text          # ("S&P 500" in a name is not an answer figure)


# AI-CONTENT/OWN-AI (#2595, post-launch): a how-to piece keeps its numbered steps on their own lines inside ONE held line, the cite on the
# last line; the composer keeps it as one held block, in order, never a held line per step
STEPS = ("- To compare banks' rupee rates, set each against the day's reference rate of 84.50.\n1. Find the reference rate for the day."
         "\n2. Ask each bank for its rate and fees.\n3. Work out the total rupees, 2.4% apart at most.\n4. Add the fees. (FinLit Learn: "
         "Sending money abroad › How to compare · 24 Dec 2026, finlitventures.com/learn/economy/remittances#how)")


def test_n_a_how_to_piece_keeps_its_steps_together_with_the_cite_on_the_last_line(on):
    lines = ["From FinLit Learn:", STEPS,
             "- A bank's rate is its rupees per dollar after its margin. (FinLit Learn: Sending money abroad › What it is · 24 Dec 2026, "
             "finlitventures.com/learn/economy/remittances#what)"]
    got = explain.compose("How do I compare banks' rupee rates when sending money abroad?", lines)
    assert STEPS in got["lines"]                                          # the piece whole: every step, in order, the cite after step 4
    text = "\n".join(got["lines"])
    assert text.index("\n1. Find") < text.index("\n2. Ask") < text.index("\n3. Work") < text.index("\n4. Add the fees. (FinLit Learn:")
    assert not any(x.startswith(("1. Find", "2. Ask", "3. Work", "4. Add")) for x in got["lines"])     # no step is a held line of its own


def test_o_a_cut_how_to_piece_ends_at_a_whole_step():
    cut = ("- To compare banks' rupee rates, set each against the day's reference rate of 84.50.\n1. Find the reference rate for the day."
           "\n2. Ask each bank for its rate and fees.\n3. Work out the total… (FinLit Learn: Sending money abroad › How to compare · 24 Dec 2026, "
           "finlitventures.com/learn/economy/remittances#how)")
    got = explain.trim_cut(cut)
    assert got.startswith("- To compare banks' rupee rates, set each against the day's reference rate of 84.50.\n1. Find the reference rate "
                          "for the day.\n2. Ask each bank for its rate and fees. (FinLit Learn:")
    assert "3. Work out" not in got


def test_p_a_step_number_is_never_a_sentence_of_its_own():
    assert explain._sentences("To compare, set each against 84.50.\n1. Find the rate.\n2. Ask each bank.") == [
        "To compare, set each against 84.50.", "1. Find the rate.", "2. Ask each bank."]



# the owner's ten points (24 Dec 2026, BROWSER-MULTIBAGG M9/M10): D1 DIRECT, the first two sentences answer the question
def test_q_the_lead_opens_with_the_answer_block_not_a_header(on):
    got = explain.compose("Is the US economy slowing?", ["From FinLit Learn:", "- **Is the US economy slowing?** The US figures point in "
                          "different directions: GDP grew 4.3% a year in Jul–Sep 2026. (FinLit Learn: The US economy › Questions people ask › Is the "
                          "US economy slowing? · 24 Dec 2026, finlitventures.com/learn/economy/us#faq)"])
    assert got["lines"][0].startswith("- **Is the US economy slowing?** The US figures point in different directions: GDP grew 4.3%")


# the owner's D2 EXPLAINS: when no held line reads the figure, the Glossary's plain meaning of the measure asked (FinLit's own text, cited)
def test_s_the_glossarys_meaning_of_the_measure_asked_fills_what_it_means(on):
    lines = ["- TITAN operating margin: 12.1% in Jul–Sep 2026, against 11.4% a year earlier (FinLit's results data, finlitventures.com/stocks/TITAN)"]
    got = explain.compose("What is Titan's operating margin?", lines)
    m = got["parts"]["meaning"]
    assert m and m[0].startswith("Operating margin (OPM): The share of revenue left after operating costs")
    assert "(FinLit Glossary: Operating margin (OPM), finlitventures.com/glossary#operating-margin-opm)" in m[0]
    assert explain.figures_not_held(m[0], lines) == []            # no figure the lines do not hold


@pytest.mark.parametrize("question", [
    "What is India's current account deficit as a share of GDP?",       # "current account" (a bank deposit) is the front of a longer term
    "What do promoter pledging and promoter selling tell an investor?",  # "promoter" is the front of "promoter pledging"
    "Is the stock market open on this holiday?",                        # no measure named
])
def test_t_no_glossary_meaning_for_the_front_of_a_longer_term_or_no_measure(question):
    assert explain.glossary_meaning(question, "- x (FinLit Learn: X · 24 Dec 2026, finlitventures.com/learn/x)") is None


def test_u_a_glossary_meaning_is_never_the_guarded_target_price_and_never_a_figure_or_a_cause(monkeypatch):
    from finlit.ask import pages
    fake = [{"term": "Target price", "meaning": "An analyst's estimate of a share's future price.", "why": "It is an opinion.", "id": "tp"},
            {"term": "Book value", "meaning": "Assets less liabilities, about 120 crore here.", "why": "x", "id": "bv"},
            {"term": "Gross margin", "meaning": "Revenue less the cost of goods sold.", "why": "It falls because of input costs.", "id": "gm"}]
    monkeypatch.setattr(pages, "glossary_terms", lambda: fake)
    monkeypatch.setattr(explain, "_GLOSS_PHRASES", {})
    for q in ("What is the target price of TCS?", "What is the book value of TCS?", "What is the gross margin of TCS?"):
        assert explain.glossary_meaning(q, "- x") is None, q


def test_w_b3s_answershape_reads_the_composed_text_as_its_parts(on):
    # one shape on every path: the graders' explains check (answershape.parse / problems) reads what the composer wrote
    from finlit.ask import answershape
    got = explain.compose(Q_FLOW, FLOWS)
    p = answershape.parse("\n".join(got["lines"]), got["followups"])
    assert p.lead == FLOWS[1]
    assert p.meaning == got["parts"]["meaning"]
    assert p.context == got["parts"]["context"] or p.missing.get("context") == got["parts"]["missing"].get("context")
    assert p.watch == [] and p.followups == got["followups"]
    assert not [x for x in answershape.followup_problems(Q_FLOW, got["followups"])]       # describe-only follow-ups, by B3's own rule


def test_x_the_term_the_question_names_first_and_never_a_denominator():
    q = "What is a QIP, and why do companies use it instead of a rights issue?"
    assert explain.glossary_meaning(q, "- x").startswith("QIP (qualified institutions placement):")
    assert explain.glossary_meaning("What is India's fiscal deficit as a share of GDP?", "- x").startswith("Fiscal deficit:")


# the owner's D9: two or three follow-ups FinLit answers from what it holds (B3's chips, #2584)
def test_y_follow_ups_come_from_the_faqs_the_answers_own_lines_cite_and_the_glossary_term():
    shown = ["- China grew 4.8% (FinLit Learn: China › Questions people ask › How is China's economy doing now? · 24 Dec 2026, x#faq)",
             "- Property (FinLit Learn: China property › Questions people ask › How deep is China's property crisis? · 24 Dec 2026, x#faq)",
             "- Tips (FinLit Learn: Tips › Questions people ask › Should I buy Chinese stocks now? · 24 Dec 2026, x#faq)"]
    got = explain.followups_for("How exposed is the world economy to a slowdown in China?", shown, glossary_term="Gross domestic product (GDP)")
    assert got == ["How is China's economy doing now?", "How deep is China's property crisis?", "What is Gross domestic product?"]
    assert explain.followups_for("How is China's economy doing now?", shown[:1]) == []        # never the member's own question back
    from finlit.ask import answershape
    assert not answershape.followup_problems("How exposed is the world economy to a slowdown in China?", got)


# OWN-AI's blocks (24 Dec 2026): drivers are Context, the watch lead is What to watch, never "What it means"; the headers are not drawn in a part
def test_z_own_ais_drivers_block_is_context_and_its_watch_block_is_watch(on):
    lines = ["- India's CPI inflation was 6.09% in Oct 2026. (FinLit Learn: Inflation › Questions people ask › What is inflation now? · 24 Dec 2026, "
             "finlitventures.com/learn/economy/inflation#faq)",
             "", explain.DRIVERS_HEAD,
             "- Food prices drive most of the swings: vegetables alone moved CPI by more than a point. (FinLit Learn: Inflation › What moves it · "
             "24 Dec 2026, finlitventures.com/learn/economy/inflation#drivers)",
             "", explain.WATCH_HEAD,
             "- November CPI is due on 12 Dec 2026. (FinLit Learn: Inflation › What to watch next · 24 Dec 2026, finlitventures.com/learn/economy/inflation#watch)"]
    got = explain.compose("What is India's CPI inflation now?", lines)
    p = got["parts"]
    assert p["context"] == [lines[3][2:]] and "context" not in p["missing"]
    assert p["watch"] == [lines[6][2:]]
    assert lines[3][2:] not in p["meaning"]
    text = "\n".join(got["lines"])
    assert explain.DRIVERS_HEAD not in text and explain.WATCH_HEAD not in text
    assert text.index("2. Context") < text.index("Food prices") < text.index("3. What to watch") < text.index("November CPI")
