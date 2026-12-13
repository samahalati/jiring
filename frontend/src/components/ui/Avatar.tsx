const HUES = ["#cf2d4d", "#2563eb", "#0e7c5b", "#a8650f", "#6b4fc4", "#0f1b4d"];
export function Avatar({ name, size = 36 }: { name: string; size?: number }) {
  const hue = HUES[[...name].reduce((a, c) => a + c.charCodeAt(0), 0) % HUES.length];
  return (
    <span
      aria-hidden
      className="inline-grid shrink-0 place-items-center rounded-full font-bold text-white"
      style={{ width: size, height: size, background: hue, fontSize: size * 0.42 }}
    >
      {[...name.trim()][0] ?? "؟"}
    </span>
  );
}
