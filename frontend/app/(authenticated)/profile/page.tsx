import { IPSForm } from "@/components/IPSForm";
import { ProfileChat } from "@/components/ProfileChat";
import { getProfile } from "@/lib/api";
import { DEMO_MODE } from "@/lib/demo-mode";

export const dynamic = "force-dynamic";

export default async function ProfilePage() {
  const profile = await getProfile().catch(() => ({}));

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-xl font-semibold">Profile</h1>
        <p className="mt-1 text-sm text-text-muted">
          The advisor builds the model composition from this investment policy plus your
          themes and excluded sectors.
        </p>
      </div>

      <IPSForm initial={profile} />

      {DEMO_MODE ? null : (
        <div>
          <h2 className="text-base font-semibold">Themes &amp; constraints</h2>
          <p className="mt-1 text-sm text-text-muted">
            Edit themes (with conviction weights) and excluded sectors by chatting. Changes apply when you confirm.
          </p>
          <div className="mt-4">
            <ProfileChat />
          </div>
        </div>
      )}
    </div>
  );
}
