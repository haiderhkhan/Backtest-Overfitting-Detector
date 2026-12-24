/** Fixed text. It is there from the first second, so there is something to read during a slow build. */

import { DOUBTS, GLOSSARY, LIMITATIONS_URL, STEPS } from '../content'
import { Link } from './ui'

export function HowItWorks() {
  return (
    <section aria-labelledby="how">
      <h2 id="how">How it works</h2>
      <ol className="steps">
        {STEPS.map((step) => (
          <li key={step.title}>
            <h3>{step.title}</h3>
            <p>{step.text}</p>
          </li>
        ))}
      </ol>
    </section>
  )
}

export function ReadThisFirst() {
  return (
    <section className="doubts" aria-labelledby="doubts">
      <h2 id="doubts">Read this before believing it</h2>
      <ul>
        {DOUBTS.map((doubt) => (
          <li key={doubt.title}>
            <h3>{doubt.title}</h3>
            <p>{doubt.text}</p>
          </li>
        ))}
      </ul>
      <p>
        The full list is in <Link href={LIMITATIONS_URL}>docs/LIMITATIONS.md</Link>.
      </p>
    </section>
  )
}

export function Glossary() {
  return (
    <section aria-labelledby="glossary">
      <h2 id="glossary">Glossary</h2>
      <dl className="glossary">
        {GLOSSARY.map(({ term, text }) => (
          <div key={term}>
            <dt>{term}</dt>
            <dd>{text}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
