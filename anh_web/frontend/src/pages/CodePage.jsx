import PageIntro from "../components/PageIntro.jsx";
import DevView from "../components/DevView.jsx";
import CodeMap from "../components/CodeMap.jsx";
import CreditsCard from "../components/CreditsCard.jsx";

// Code page: the developer view (roofline math, Verilog, Python, raw API JSON)
// for whatever design the sidebar has selected.
export default function CodePage(props) {
  return (
    <>
      <PageIntro page="code" />
      <CodeMap />
      <DevView estimate={props.estimate} request={props.request} />
      <CreditsCard />
    </>
  );
}
