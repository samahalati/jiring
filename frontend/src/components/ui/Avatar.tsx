const HUES = ["#b5105f", "#6d28d9", "#0a7f74", "#c2410c", "#4c1d95", "#230a22"];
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
