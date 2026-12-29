"use client";
import { useEffect, useState, type ReactNode } from "react";
import {
  startAuthentication,
  startRegistration,
} from "@simplewebauthn/browser";
import {
  ChefHat,
  KeyRound,
  ArrowRight,
  Users,
  UserRound,
  LogOut,
} from "lucide-react";
import { Button } from "./ui/button";
import { Panel } from "./shared";
type Role = "owner" | "admin" | "caregiver" | "viewer";
export type Space = { id: string; name: string; personal: boolean; role: Role };
type Invitation = { id: string; name: string; role: Role; handle: string };
type Profile = {
  id: string;
  handle: string;
  recent: boolean;
  spaces: Space[];
  invites: Invitation[];
};
type Member = { id: string; handle: string; role: Role; pending: boolean };
const guest: Space = {
  id: "demo",
  name: "Demo kitchen",
  personal: true,
  role: "viewer",
};
async function api(path: string, body?: object) {
  const r = await fetch("/api/auth/" + path, {
    cache: "no-store",
    ...(body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-CookPlate": "1" },
          body: JSON.stringify(body),
        }
      : {}),
  });
  if (!r.ok) throw r.status;
  return r.json();
}
function message(e: unknown) {
  if (e === 409)
    return "That account or passkey is already registered. Check your details.";
  if (e === 429) return "Too many attempts. Please wait before trying again.";
  if (e === 403) return "This action requires permission or a fresh sign-in.";
  if (e === 422) return "Check the name or account ID and try again.";
  if (e === 503)
    return "The kitchen service is unavailable. You can still try the demo.";
  if (e instanceof Error && e.name === "NotAllowedError")
    return "Passkey verification was cancelled or timed out.";
  return "Could not complete that request. Please try again.";
}
async function passkey(action: "login" | "register" | "backup", handle = "") {
  const optionsJSON = await api("begin", { action, handle });
  const credential =
    action === "login"
      ? await startAuthentication({ optionsJSON })
      : await startRegistration({ optionsJSON });
  await api("finish", credential);
}
function Team({ space }: { space: Space }) {
  const [rows, setRows] = useState<Member[]>([]),
    [target, setTarget] = useState(""),
    [role, setRole] = useState("viewer");
  const [notice, setNotice] = useState(""),
    [busy, setBusy] = useState(false);
  const roles =
    space.role === "owner"
      ? ["viewer", "caregiver", "admin"]
      : ["viewer", "caregiver"];
  const load = () => api("team?space=" + space.id).then(setRows);
  useEffect(() => {
    void load().catch(() => setNotice("Could not load members."));
  }, [space.id]);
  async function change(account: string, action: string, next = "viewer") {
    if (action === "remove" && !confirm("Remove access to this kitchen?"))
      return;
    setBusy(true);
    setNotice("");
    try {
      await api("team", { space: space.id, account, action, role: next });
      await load();
      setTarget("");
      setNotice(
        action === "invite"
          ? "Invitation sent. It expires in 48 hours."
          : "Team updated.",
      );
    } catch (e) {
      setNotice(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Panel>
      <h2>Manage team</h2>
      <p>
        Ask the person to create a CookPlate account, then verify their account
        ID with them before inviting. They accept in their account.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void change(target.trim(), "invite", role);
        }}
      >
        <label>
          Account ID
          <input
            required
            value={target}
            onChange={(e) => setTarget(e.target.value)}
            placeholder="Paste the account ID"
          />
        </label>
        <label>
          Role
          <select value={role} onChange={(e) => setRole(e.target.value)}>
            {roles.map((r) => (
              <option key={r}>{r}</option>
            ))}
          </select>
        </label>
        <p>
          Viewers can read plans and inventory. Caregivers can also edit, scan,
          plan and rate. Admins can also manage caregivers and viewers.
        </p>
        <Button disabled={busy}>Invite member</Button>
      </form>
      <p role="status">{notice}</p>
      {rows.map((m) => (
        <div className="member" key={m.id}>
          <strong>@{m.handle}</strong>
          {m.pending && <small>Pending</small>}
          {!roles.includes(m.role) ? (
            <span>{m.role}</span>
          ) : (
            <>
              {m.pending ? (
                <span>{m.role}</span>
              ) : (
                <select
                  aria-label={"Role for " + m.handle}
                  disabled={busy}
                  value={m.role}
                  onChange={(e) => change(m.id, "role", e.target.value)}
                >
                  {roles.map((r) => (
                    <option key={r}>{r}</option>
                  ))}
                </select>
              )}
              <button
                className="link"
                disabled={busy}
                onClick={() => change(m.id, m.pending ? "cancel" : "remove")}
              >
                {m.pending ? "Cancel" : "Remove"}
              </button>
            </>
          )}
        </div>
      ))}
    </Panel>
  );
}
export function Access({
  children,
}: {
  children: (space: Space) => ReactNode;
}) {
  const [profile, setProfile] = useState<Profile | null>(null),
    [active, select] = useState(""),
    [demo, setDemo] = useState(false),
    [manage, setManage] = useState(false);
  const [busy, setBusy] = useState(false),
    [loading, setLoading] = useState(true),
    [error, setError] = useState(""),
    [register, setRegister] = useState(false),
    [handle, setHandle] = useState(""),
    [org, setOrg] = useState("");
  const space =
    profile?.spaces.find((s) => s.id === active) ?? profile?.spaces[0];
  async function refresh() {
    const data = (await api("me")) as Profile;
    setProfile(data);
  }
  useEffect(() => {
    let alive = true;
    async function check() {
      try {
        const p = (await api("me")) as Profile;
        if (alive) setProfile(p);
      } catch (e) {
        if (alive) {
          setProfile(null);
          setManage(false);
          if (e !== 401) setError(message(e));
        }
      } finally {
        if (alive) setLoading(false);
      }
    }
    if (!demo) void check();
    const onFocus = () => {
      if (!demo && document.visibilityState === "visible") void check();
    };
    const timer = window.setInterval(() => {
      if (!demo && profile) void check();
    }, 60000);
    document.addEventListener("visibilitychange", onFocus);
    window.addEventListener("cookplate-access", onFocus);
    return () => {
      alive = false;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", onFocus);
      window.removeEventListener("cookplate-access", onFocus);
    };
  }, [demo, profile?.id]);
  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  async function signOut(all = false) {
    await api("logout?everywhere=" + all, {});
    setProfile(null);
    setManage(false);
    select("");
    setHandle("");
    setRegister(false);
    new BroadcastChannel("cp-auth").postMessage("logout");
  }
  useEffect(() => {
    const channel = new BroadcastChannel("cp-auth");
    channel.onmessage = () => {
      setProfile(null);
      setManage(false);
      select("");
    };
    return () => channel.close();
  }, []);
  if (loading)
    return (
      <main className="wrap notice" role="status">
        Opening CookPlate…
      </main>
    );
  if (demo)
    return (
      <>
        <div className="accountbar">
          <div className="wrap">
            <b>Demo kitchen</b>
            <span>Sample data only · Changes aren’t saved</span>
            <button
              onClick={() => {
                setDemo(false);
                setError("");
              }}
            >
              Exit demo
            </button>
          </div>
        </div>
        {children(guest)}
      </>
    );
  if (!profile || !space)
    return (
      <main className="wrap entry">
        <section>
          <div className="brand">
            <span>
              <ChefHat />
            </span>
            CookPlate<em>AI</em>
          </div>
          <h1>
            One kitchen.
            <br />A week of meals.
          </h1>
          <p>Plan for yourself or share a kitchen with your care team.</p>
          <div className="entryart" aria-hidden />
        </section>
        <Panel>
          <span className="eyebrow">
            <KeyRound size={17} />
            Secure access
          </span>
          <h2>{register ? "Create your account" : "Welcome back"}</h2>
          <p>
            {register
              ? "Start with a personal kitchen. Create or join an organization from your account."
              : "Use your device PIN, fingerprint or face recognition to sign in with a passkey."}
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void run(async () => {
                await passkey(
                  register ? "register" : "login",
                  register ? handle : "",
                );
                await refresh();
                setManage(register);
                setRegister(false);
              });
            }}
          >
            {register && (
              <label>
                Account name
                <input
                  required
                  minLength={3}
                  maxLength={32}
                  pattern="[A-Za-z0-9_\-]{3,32}"
                  autoComplete="username"
                  placeholder="e.g. river_kitchen"
                  value={handle}
                  onChange={(e) => setHandle(e.target.value)}
                />
                <small>
                  3–32 letters, numbers, underscores or hyphens. Keep personal
                  details out.
                </small>
              </label>
            )}
            {error && (
              <p role="alert" className="warning">
                {error}
              </p>
            )}
            <Button disabled={busy} className="w-full">
              {busy
                ? "Please wait…"
                : register
                  ? "Create passkey"
                  : "Sign in with passkey"}
              <ArrowRight size={17} />
            </Button>
          </form>
          <button
            className="link"
            disabled={busy}
            onClick={() => {
              setError("");
              setRegister(!register);
            }}
          >
            {register
              ? "Already registered? Sign in"
              : "Create an individual or team account"}
          </button>
          <hr />
          <p>
            Just exploring? Try the menu and shopping list with example food.
          </p>
          <Button
            disabled={busy}
            variant="outline"
            className="w-full"
            onClick={() => setDemo(true)}
          >
            Try the demo
          </Button>
        </Panel>
      </main>
    );
  return (
    <>
      <div className="accountbar">
        <div className="wrap">
          <select
            aria-label="Active kitchen"
            value={space.id}
            onChange={(e) => {
              select(e.target.value);
              setManage(false);
              setError("");
            }}
          >
            {profile.spaces.map((s) => (
              <option value={s.id} key={s.id}>
                {s.name} · {s.role}
              </option>
            ))}
          </select>
          <button
            onClick={() => {
              setError("");
              setManage(!manage);
            }}
          >
            <UserRound size={16} />
            {manage ? "Back to kitchen" : "Account & team"}
            {profile.invites.length > 0
              ? " (" + profile.invites.length + ")"
              : ""}
          </button>
          <button disabled={busy} onClick={() => run(() => signOut())}>
            <LogOut size={15} />
            Sign out
          </button>
        </div>
      </div>
      {error && (
        <p role="alert" className="wrap warning">
          {error}
        </p>
      )}
      {!manage ? (
        <div key={profile.id + space.id + space.role}>{children(space)}</div>
      ) : (
        <main className="wrap account">
          <div className="title">
            <h1>Account & team</h1>
            <Button onClick={() => setManage(false)}>Open kitchen</Button>
          </div>
          <div className="accountgrid">
            <Panel>
              <h2>@{profile.handle}</h2>
              <p>Share this account ID with the person inviting you.</p>
              <code>{profile.id}</code>
              <button
                className="link"
                onClick={() =>
                  run(async () => {
                    await navigator.clipboard.writeText(profile.id);
                    setError("Account ID copied.");
                  })
                }
              >
                Copy account ID
              </button>
              <h3>Account security</h3>
              <p>
                Add a backup passkey on another device before you lose access.
                There’s no password reset. Sign in again to add a key after ten
                minutes.
              </p>
              <button
                disabled={busy || !profile.recent}
                className="link"
                onClick={() =>
                  run(async () => {
                    await passkey("backup");
                    await refresh();
                    setError("Backup passkey added.");
                  })
                }
              >
                Add backup passkey
              </button>
              <button
                className="link"
                disabled={busy}
                onClick={() => run(() => signOut(true))}
              >
                Sign out everywhere
              </button>
            </Panel>
            <Panel>
              <h2>Organizations</h2>
              {profile.invites.map((i) => (
                <div key={i.id}>
                  <p>
                    @{i.handle} invited you to {i.name} as {i.role}.
                  </p>
                  {[true, false].map((accept) => (
                    <Button
                      disabled={busy}
                      key={String(accept)}
                      variant={accept ? "default" : "outline"}
                      onClick={() =>
                        run(async () => {
                          await api(
                            "respond?invite=" + i.id + "&accept=" + accept,
                            {},
                          );
                          await refresh();
                        })
                      }
                    >
                      {accept ? "Join" : "Decline"}
                    </Button>
                  ))}
                </div>
              ))}
              <button
                className="link"
                disabled={busy}
                onClick={() => run(refresh)}
              >
                Refresh invitations
              </button>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void run(async () => {
                    const data = await api("organization", {
                      name: org.trim(),
                    });
                    await refresh();
                    select(data.id);
                    setOrg("");
                  });
                }}
              >
                <label>
                  New organization
                  <input
                    required
                    minLength={2}
                    maxLength={60}
                    value={org}
                    placeholder="Organization name"
                    onChange={(e) => setOrg(e.target.value)}
                  />
                </label>
                <Button disabled={busy}>
                  <Users size={17} />
                  Create organization
                </Button>
              </form>
              <p>
                You’ll own a new shared kitchen. Your personal food and meals
                stay private.
              </p>
            </Panel>
            {!space.personal && ["owner", "admin"].includes(space.role) && (
              <Team key={space.id} space={space} />
            )}
          </div>
        </main>
      )}
    </>
  );
}
