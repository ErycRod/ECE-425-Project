import Icon from "./Icon.jsx";
import { findPage } from "../levels.js";

// numbered levels; Home and Code have no number
const LEVEL_NUMBER = { beginner: 1, intermediate: 2, advanced: 3 };

// Page heading: a small label (level and Bloom's verbs), the page name, and one line on its goal.
export default function PageIntro(props) {
  const page = findPage(props.page);
  let label = page.bloom;
  if (LEVEL_NUMBER[page.key]) {
    label = "Level " + LEVEL_NUMBER[page.key] + " · " + page.bloom;
  }
  return (
    <div className="page-intro">
      <p className="eyebrow">{label}</p>
      <h1 className="level-head-title">
        <span className="title-icon" aria-hidden="true">
          <Icon name={page.icon} size={24} />
        </span>
        {page.name}
      </h1>
      <p className="level-head-lead">{props.goal || page.goal}</p>
    </div>
  );
}
