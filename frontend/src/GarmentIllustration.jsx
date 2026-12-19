// Schematic previews for catalog entries without product photography.
export default function GarmentIllustration({ garment: g }) {
  const color = /^#[0-9a-f]{6}$/i.test(g.color_hex) ? g.color_hex : "#888888";
  const longSleeve = ["long", "three_quarter"].includes(g.sleeve_type);
  const sleeveless = g.sleeve_type === "sleeveless";
  const outline = { fill: color, stroke: "#39434a", strokeWidth: 2.4, strokeLinejoin: "round" };
  let shape;
  if (g.category === "bottom") {
    shape = ["a_line", "flared"].includes(g.silhouette)
      ? "M66 37 L134 37 L158 157 Q100 170 42 157 Z"
      : "M68 37 L132 37 L141 162 L108 162 L100 83 L92 162 L59 162 Z";
  } else if (g.category === "dress") {
    shape = "M72 29 L88 25 Q100 39 112 25 L128 29 L151 53 L138 69 L126 61 L122 91 L158 161 Q100 173 42 161 L78 91 L74 61 L62 69 L49 53 Z";
  } else {
    const sleeve = sleeveless ? "L130 55 L125 68" : longSleeve
      ? "L145 48 L157 112 L138 117 L126 69"
      : "L148 48 L143 76 L127 70";
    const left = sleeveless ? "L70 55" : longSleeve
      ? "L62 117 L43 112 L55 48" : "L57 76 L52 48";
    shape = `M72 30 L88 26 Q100 38 112 26 L128 30 ${sleeve} L128 133 L72 133 L74 69 ${left} Z`;
  }
  return <svg className="garment-illustration" viewBox="0 0 200 190" role="img"
    aria-label={`Illustration of ${g.name}`}>
    <path d={shape} {...outline} />
    {g.category === "bottom" ? <path d="M67 44 L133 44" className="garment-seam" /> : <>
      {g.neckline === "v_neck" ? <path d="M87 27 L100 51 L113 27" className="garment-seam" />
        : g.neckline === "square" ? <path d="M87 27 L87 43 L113 43 L113 27" className="garment-seam" />
        : <path d="M87 27 Q100 46 113 27" className="garment-seam" />}
      {g.silhouette === "wrap" && <path d="M112 32 L77 91 L125 104" className="garment-seam" />}
      {g.waistline !== "none" && <path d="M78 90 L122 90" className="garment-seam" />}
      {g.category === "outerwear" && <path d="M100 40 L100 132" className="garment-seam" />}
    </>}
  </svg>;
}
