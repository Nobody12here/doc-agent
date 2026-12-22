/** Where a document came from: the made-up sample library, or a copied public page. */
export default function SourceNote({ source, fetched, reviewed, publisher }) {
  const date = (value) => <time dateTime={value}>{value}</time>;
  if (!source) return <>Sample document. {publisher}. Last reviewed {date(reviewed)}.</>;
  return (
    <>
      Copied from <a href={source} rel="noopener noreferrer">the ICT Administration website</a> on {date(fetched)}. Last
      updated there {date(reviewed)}. Unofficial copy: check the official page before you act.
    </>
  );
}
