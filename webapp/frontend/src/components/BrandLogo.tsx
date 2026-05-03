export default function BrandLogo({ size = 'md' }: { size?: 'sm' | 'md' | 'lg' }) {
  return (
    <span className={`brand-logo brand-logo-${size}`}>
      <img src="/mlb-logo.svg" alt="MLB Picks logo" />
    </span>
  )
}
