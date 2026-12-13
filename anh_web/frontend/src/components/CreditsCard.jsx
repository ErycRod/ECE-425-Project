import Icon from "./Icon.jsx";

// Code page, bottom: who built the site and whose work and data it builds on.
export default function CreditsCard() {
  return (
    <section className="card span-2 credits">
      <div className="card-header">
        <h2 className="card-title card-title-icon">
          <Icon name="sparkle" size={15} /> Credits and acknowledgments
        </h2>
      </div>
      <ul className="credits-list">
        <li>
          Built by Lucius Casertano and Anh Tran Lecong for ECE 425/525 (University of Arizona, Fall
          2026, team P10).
        </li>
        <li>
          Thanks to Eryc Rodriguez for the SmolVLM-256M integration and the measured workload profile
          that every number on this site builds on.
        </li>
        <li>
          Model: SmolVLM-256M-Instruct by Hugging Face. Accuracy questions: VQAv2 validation set
          (COCO images). Hardware results: AMD Vivado for the Zynq-7020.
        </li>
        <li>
          Thanks to Dr. Jyotikrishna Dass and Lydia Obeng for their feedback on the mid-project
          version.
        </li>
      </ul>
    </section>
  );
}
