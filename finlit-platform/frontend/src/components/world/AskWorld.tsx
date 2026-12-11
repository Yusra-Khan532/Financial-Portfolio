// FinLit AI from the Global Desk (Global Desk Part 20, docs/WORLD.md D121-D124, task #649). Three pieces, styles in styles/world-ask.css (wak-):
//  - AskAboutStory: the reading pane's and the story page's "Ask FinLit AI about this story": the story's pre-answered questions (every plan, at
//    once, never counted) and "Ask your own question", each opening the FinLit AI panel about this story;
//  - AskWorldButton: the same opening from a driver card, the sector heat page or a page's global links;
//  - AskWorldBlock: inside the panel, the subject it was opened about, its questions, and "Back to all questions".
// Nothing here is shown while the desk is closed to the reader: the pane, the heat page and the links block are themselves hidden then.
import { useLocation } from "react-router";
import { openAiAbout, type AskContext } from "../assistantEvents";
import { Icon } from "../../lib/icons";
import { ASK_NOTE, ASK_OWN, ASK_TITLE, BLOCK_NOTE, aboutLine, suggestedFor, useStoryQuestions, type StoryQuestion } from "../../lib/worldAsk";
import "../../styles/world-ask.css";

const answerOf = (x: StoryQuestion): NonNullable<AskContext["answer"]> => ({ q: x.q, a: x.a, cite: x.cite, label: x.label });

export function AskAboutStory({ id, title }: { id: number; title: string }) {
  const { pathname } = useLocation();
  const q = useStoryQuestions(id);
  const base = { kind: "story" as const, id: String(id), label: title, page: `/world/story/${id}`, from: pathname };
  const qs = q.data?.questions ?? [];
  return (
    <section className="wak" aria-labelledby={`wak-h-${id}`}>
      <h3 id={`wak-h-${id}`} className="wak-h">{ASK_TITLE}</h3>
      {q.isLoading ? <div className="wak-skel" aria-hidden="true" />
        : qs.length > 0 && <ul className="wak-qs" aria-label="Questions about this story, answered from the desk's data">
          {qs.slice(0, 4).map((x) => <li key={x.id}><button type="button" className="wak-q" aria-haspopup="dialog"
            onClick={() => openAiAbout({ ...base, answer: answerOf(x) })}>{x.q}</button></li>)}
        </ul>}
      <p className="wak-row">
        <button type="button" className="btn wak-own" aria-haspopup="dialog" onClick={() => openAiAbout(base)}>{ASK_OWN}</button>
        <span className="wak-note">{ASK_NOTE}</span>
      </p>
    </section>
  );
}

export function AskWorldButton({ kind, id, label, page, text }: { kind: AskContext["kind"]; id: string; label: string; page: string; text: string }) {
  const { pathname } = useLocation();
  return <button type="button" className="btn wak-open" aria-haspopup="dialog" onClick={() => openAiAbout({ kind, id, label, page, from: pathname })}>{text}</button>;
}

/** Inside the FinLit AI panel: the subject's pre-answered (a story) and written questions. */
export function AskWorldBlock({ ctx, onAnswer, onAsk, onLeave }: {
  ctx: AskContext; onAnswer: (a: NonNullable<AskContext["answer"]>) => void; onAsk: (q: string) => void; onLeave: () => void;
}) {
  const story = ctx.kind === "story" ? Number(ctx.id) : 0;
  const q = useStoryQuestions(story, story > 0);
  const pre = q.data?.questions ?? [];
  return (
    <section className="wak-panel" aria-label={aboutLine(ctx)}>
      <p className="wak-about"><b>{aboutLine(ctx)}</b> <button type="button" className="wak-leave" onClick={onLeave}>Back to all questions</button></p>
      {pre.length > 0 && <ul className="aif-qs" aria-label="Answered from the desk's data">
        {pre.map((x) => <li key={x.id}><button type="button" className="aif-q" onClick={() => onAnswer(answerOf(x))}><Icon name="chat" /><span>{x.q}</span><Icon name="arrow" /></button></li>)}</ul>}
      <ul className="aif-qs" aria-label="Ask FinLit AI">
        {suggestedFor(ctx).map((s) => <li key={s}><button type="button" className="aif-q" onClick={() => onAsk(s)}><Icon name="chat" /><span>{s}</span><Icon name="arrow" /></button></li>)}</ul>
      <p className="wak-note">{BLOCK_NOTE}</p>
    </section>
  );
}
