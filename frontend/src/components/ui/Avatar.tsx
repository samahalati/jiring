const HUES = ["#ff4f70", "#4aa3e8", "#1f9d78", "#e8a23a", "#8a6fe8", "#14113a"];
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
