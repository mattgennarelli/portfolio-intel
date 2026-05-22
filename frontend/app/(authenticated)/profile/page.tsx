import { IPSForm } from "@/components/IPSForm";
import { ProfileChat } from "@/components/ProfileChat";
import { getProfile } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function ProfilePage() {
  const profile = await getProfile().catch(() => ({}));

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-xl font-semibold">Profile</h1>
        <p className="mt-1 text-sm text-text-muted">
          The PM advisor reads your IPS (below) plus your themes/constraints
          (chat editor) to build the model composition on every render.
        </p>
      </div>

      <IPSForm initial={profile} />

      <div>
        <h2 className="text-base font-semibold">Themes &amp; constraints</h2>
        <p className="mt-1 text-sm text-text-muted">
          Edit themes (with conviction weights) and excluded sectors by chatting. Changes apply when you confirm.
        </p>
        <div className="mt-4">
          <ProfileChat />
        </div>
      </div>
    </div>
  );
}
