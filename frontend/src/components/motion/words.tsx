/** Headline that rises word by word. Pure CSS: no flash before hydration. */
export function Words({ text }: { text: string }) {
  return text.split(" ").map((word, index) => (
    <span key={index}>
      {index > 0 && " "}
      <span className="mot">
        <span style={{ animationDelay: `${80 + index * 70}ms` }}>{word}</span>
      </span>
    </span>
  ));
}
