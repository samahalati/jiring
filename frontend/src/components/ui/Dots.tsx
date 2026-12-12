export const Dots = ({ label = "در حال بارگذاری" }: { label?: string }) => (
  <span className="dots" role="status" aria-label={label}>
    <i /><i /><i />
  </span>
);
