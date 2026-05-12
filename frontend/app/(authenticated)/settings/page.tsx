export default function SettingsPage() {
  return (
    <div>
      <h1 className="text-xl font-semibold">Settings</h1>
      <ul className="mt-6 space-y-3 text-sm text-text-muted">
        <li>Account selector — switch between Roth, joint (Phase 1.5), and other accounts.</li>
        <li>Alert preferences — channel, severity threshold, ticker mutes.</li>
        <li>Telegram chat ID — paired via /chatid on the bot.</li>
        <li>Logout</li>
      </ul>
    </div>
  );
}
