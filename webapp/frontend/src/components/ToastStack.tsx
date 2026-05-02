import { CheckCircle2, Info, X, XCircle } from 'lucide-react'

export type ToastMessage = {
  message: string
  tone?: 'success' | 'danger' | 'info'
}

export default function ToastStack({
  toast,
  onDismiss,
}: {
  toast: ToastMessage | null
  onDismiss: () => void
}) {
  if (!toast) return null

  const tone = toast.tone ?? 'info'
  const Icon = tone === 'success' ? CheckCircle2 : tone === 'danger' ? XCircle : Info

  return (
    <div className="toast-stack" aria-live="polite" aria-atomic="true">
      <div className={`toast toast-${tone}`}>
        <Icon size={17} />
        <span>{toast.message}</span>
        <button className="toast-dismiss" onClick={onDismiss} aria-label="Dismiss notification" type="button">
          <X size={15} />
        </button>
      </div>
    </div>
  )
}
