import { ProfileChat } from "@/components/ProfileChat";

export default function ProfilePage() {
  return (
    <div>
      <h1 className="text-xl font-semibold">Profile</h1>
      <p className="mt-1 text-sm text-text-muted">
        Update your themes, constraints, conviction overrides by chatting. Changes apply when you confirm.
      </p>
      <div className="mt-6">
        <ProfileChat />
      </div>
    </div>
  );
}
