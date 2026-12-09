import Icon from "./Icon.jsx";

// Code page, top: how the code below turns into the numbers on the other pages,
// as a left-to-right chain (added after pilot feedback that the Code level's link
// to the rest of the site was unclear). Each step names its file and the tab below.
const STEPS = [
  {
    icon: "cpu",
    name: "Verilog array",
    text: "One parameterized systolic array: P×P units that multiply and add.",
    file: "hw/rtl/systolic_array.v",
    tab: "Verilog tab",
  },
  {
    icon: "gauge",
    name: "Vivado synthesis",
    text: "Builds the 9 designs for the Zynq-7020 and reports clock, power, LUTs and DSPs.",
    file: "results.json",
    tab: "FPGA resources chart",
  },
  {
    icon: "layers",
    name: "Measured workload",
    text: "How many multiply-adds and weights each phase of SmolVLM really needs.",
    file: "eryc_model/profile_summary.json",
    tab: "MACs column below",
  },
  {
    icon: "zap",
    name: "Roofline model",
    text: "Each phase takes the slower of its math time and its memory time.",
    file: "perf/perf_model.py",
    tab: "Roofline math tab",
  },
  {
    icon: "scatter",
    name: "This website",
    text: "The backend runs the model for your design; the page draws the cards and charts.",
    file: "/api/estimate",
    tab: "API JSON tab",
  },
];

export default function CodeMap() {
  let items = [];
  for (let i = 0; i < STEPS.length; i++) {
    const step = STEPS[i];
    items.push(
      <li className="pipe-step" key={step.name}>
        <span className="pipe-icon">
          <Icon name={step.icon} size={22} />
        </span>
        <span className="pipe-name">
          {i + 1}. {step.name}
        </span>
        <span className="pipe-text">{step.text}</span>
        <code className="codemap-file">
          {/* allow a line break after each "/" so a long path wraps at a folder, not mid-name */}
          {step.file.split("/").map((part, i, all) => (
            <span key={i}>
              {part}
              {i < all.length - 1 ? "/" : ""}
              {i < all.length - 1 ? <wbr /> : null}
            </span>
          ))}
        </code>
        <span className="codemap-tab">{step.tab}</span>
      </li>
    );
  }

  return (
    <section className="card span-2 codemap">
      <div className="card-header">
        <h2 className="card-title card-title-icon">
          <Icon name="book" size={15} /> How the code ties into what you saw
        </h2>
      </div>
      <p className="codemap-lead">
        Every number on the other pages comes out of this chain. The tabs below show each link for
        the design picked on the left, so you can check any number by hand.
      </p>
      <ol className="pipeline">{items}</ol>
    </section>
  );
}
