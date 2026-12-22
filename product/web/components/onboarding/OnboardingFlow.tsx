"use client";

import { useEffect, useState, type FormEvent } from "react";
import { AnimatePresence, motion } from "motion/react";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  ChevronDown,
  Clock,
  Package,
  Plus,
  Receipt,
  Store,
  Trash2,
  TrendingUp,
  Users,
} from "lucide-react";

import { useAuth, type AuthUser } from "@/components/auth/auth-provider";
import BrandLink from "@/components/layout/BrandLink";
import ThemeToggle from "@/components/layout/ThemeToggle";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { apiRequest } from "@/lib/api";
import { cn } from "@/lib/utils";

const RESTAURANT_SIZES = [
  { value: "1-10", label: "1–10 employees" },
  { value: "11-25", label: "11–25 employees" },
  { value: "26-50", label: "26–50 employees" },
  { value: "51-100", label: "51–100 employees" },
  { value: "100+", label: "100+ employees" },
];

const TEAM_ROLES = [
  "Owner",
  "Manager",
  "Head Chef",
  "Sous Chef",
  "Line Cook",
  "Server",
  "Bartender",
  "Dishwasher",
];

const STEPS = [
  { label: "Restaurant", title: "Restaurant details" },
  { label: "Team", title: "Assign your team" },
  { label: "Ready", title: "You're ready" },
];

const VALUE_PROPS = [
  {
    icon: Package,
    title: "Inventory management",
    body: "Track stock, par levels, waste, and purchasing in one live view.",
  },
  {
    icon: Receipt,
    title: "AI accounting",
    body: "Reconcile invoices, food costs, labor, and margins automatically.",
  },
  {
    icon: TrendingUp,
    title: "Forecasting",
    body: "Plan purchasing, staffing, and costs with forward-looking forecasts.",
  },
];

type TeamMember = {
  id: string;
  name: string;
  email: string;
  role: string;
};

type Interaction = {
  step: string;
  responses: unknown;
};

type OnboardingState = {
  restaurant_id: number;
  required_steps: string[];
  completed_steps: string[];
  onboarding_completed: boolean;
  next_step: string | null;
  interactions: Interaction[];
};

function createMember(): TeamMember {
  const id =
    typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
  return { id, name: "", email: "", role: "" };
}

function asRecord(value: unknown): Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}

function asText(value: unknown): string {
  return typeof value === "string" ? value : "";
}

async function readError(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: unknown };
    if (typeof payload.detail === "string") return payload.detail;
    if (Array.isArray(payload.detail)) {
      const messages = payload.detail
        .map((item) =>
          item && typeof item === "object" && "msg" in item ? String(item.msg) : "",
        )
        .filter(Boolean);
      if (messages.length > 0) return messages.join(", ");
    }
  } catch {}
  return `Request failed (${response.status})`;
}

async function submitStep(step: string, responses: unknown): Promise<OnboardingState> {
  const response = await apiRequest("/onboarding/interactions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ step, responses }),
  });
  if (!response.ok) throw new Error(await readError(response));
  return (await response.json()) as OnboardingState;
}

export function OnboardingFlow() {
  const { user, updateUser } = useAuth();
  const [step, setStep] = useState(0);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [restaurantName, setRestaurantName] = useState(user?.restaurant_name ?? "");
  const [restaurantSize, setRestaurantSize] = useState("");
  const [lookingFor, setLookingFor] = useState("");
  const [team, setTeam] = useState<TeamMember[]>([]);

  const selectedSize = RESTAURANT_SIZES.find(
    (size) => size.value === restaurantSize,
  );

  useEffect(() => {
    let active = true;

    async function load() {
      try {
        const response = await apiRequest("/onboarding");
        if (!response.ok) throw new Error(await readError(response));
        const state = (await response.json()) as OnboardingState;
        if (!active) return;

        const byStep = new Map(
          state.interactions.map((interaction) => [interaction.step, interaction.responses]),
        );
        const restaurant = asRecord(byStep.get("restaurant"));
        const goals = asRecord(byStep.get("goals"));
        const personnel = asRecord(byStep.get("personnel"));

        const savedName = asText(restaurant.name);
        const savedSize = asText(restaurant.size);
        const savedLooking =
          asText(goals.looking_for) ||
          (Array.isArray(goals.goals)
            ? goals.goals.filter((goal): goal is string => typeof goal === "string").join(", ")
            : asText(goals.goals));

        if (savedName) setRestaurantName(savedName);
        if (savedSize) setRestaurantSize(savedSize);
        if (savedLooking) setLookingFor(savedLooking);
        if (Array.isArray(personnel.employees)) {
          setTeam(
            personnel.employees
              .filter((item) => item !== null && typeof item === "object")
              .map((item) => {
                const member = asRecord(item);
                return {
                  id: createMember().id,
                  name: asText(member.name),
                  email: asText(member.email),
                  role: asText(member.role),
                };
              }),
          );
        }

        if (state.onboarding_completed) {
          setStep(2);
        } else if (
          state.completed_steps.includes("restaurant") &&
          state.completed_steps.includes("goals")
        ) {
          setStep(1);
        } else {
          setStep(0);
        }
      } catch (caught) {
        if (active) {
          setError(caught instanceof Error ? caught.message : "Could not load onboarding");
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    void load();
    return () => {
      active = false;
    };
  }, []);

  async function handleDetails(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    const name = restaurantName.trim();
    const looking = lookingFor.trim();
    if (!name) {
      setError("Enter your restaurant name.");
      return;
    }
    if (!restaurantSize) {
      setError("Choose your restaurant size.");
      return;
    }
    if (!looking) {
      setError("Tell us what you're looking for.");
      return;
    }

    setSubmitting(true);
    try {
      await submitStep("restaurant", { name, size: restaurantSize });
      await submitStep("goals", { looking_for: looking });
      setStep(1);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save your restaurant.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleTeam(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    const rows = team
      .map((member) => ({
        name: member.name.trim(),
        email: member.email.trim(),
        role: member.role.trim(),
      }))
      .filter((member) => member.name || member.email || member.role);

    if (rows.some((member) => !member.name)) {
      setError("Add a name for each team member.");
      return;
    }

    setSubmitting(true);
    try {
      await submitStep("personnel", {
        employees: rows.map((member) => ({
          name: member.name,
          ...(member.email ? { email: member.email } : {}),
          ...(member.role ? { role: member.role } : {}),
        })),
      });
      setTeam((current) =>
        current.filter((member) => member.name || member.email || member.role),
      );
      setStep(2);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save your team.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleFinish() {
    setSubmitting(true);
    setError(null);
    const patch: Partial<AuthUser> = {
      onboarding_completed: true,
      onboarding_next_step: null,
    };
    try {
      const response = await apiRequest("/auth/restaurants");
      if (response.ok) {
        const restaurants = (await response.json()) as {
          restaurant_id: number;
          name: string;
          role: string;
        }[];
        const match =
          restaurants.find((item) => item.restaurant_id === user?.restaurant_id) ??
          restaurants[0];
        if (match) {
          patch.restaurant_name = match.name;
          patch.role = match.role;
        }
      }
    } catch {}
    updateUser(patch);
    setSubmitting(false);
  }

  function updateTeamMember(
    id: string,
    field: "name" | "email" | "role",
    value: string,
  ) {
    setTeam((current) =>
      current.map((member) =>
        member.id === id ? { ...member, [field]: value } : member,
      ),
    );
  }

  const detailsForm = (
    <form className="flex flex-col gap-6" onSubmit={(event) => void handleDetails(event)}>
      <div className="space-y-2">
        <h1 className="font-display text-2xl font-semibold tracking-tight sm:text-3xl">
          Restaurant details
        </h1>
        <p className="text-sm text-app-muted">
          Tell us about your restaurant so we can tailor your workspace.
        </p>
      </div>
      <FieldGroup>
        <Field>
          <FieldLabel htmlFor="onboarding-restaurant-name">Restaurant name</FieldLabel>
          <Input
            id="onboarding-restaurant-name"
            maxLength={160}
            onChange={(event) => setRestaurantName(event.target.value)}
            placeholder="Carmel Kitchen"
            required
            value={restaurantName}
          />
        </Field>
        <Field>
          <FieldLabel htmlFor="onboarding-restaurant-size">Restaurant size</FieldLabel>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button
                className={cn(
                  "flex h-9 w-full items-center justify-between rounded-md border border-input bg-transparent px-3 py-1 text-left text-base shadow-xs outline-none transition-[color,box-shadow] focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 md:text-sm dark:bg-input/30",
                  restaurantSize ? "text-foreground" : "text-muted-foreground",
                )}
                id="onboarding-restaurant-size"
                type="button"
              >
                {selectedSize?.label ?? "Select restaurant size"}
                <ChevronDown aria-hidden="true" className="size-4 text-app-muted" />
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent
              align="start"
              className="w-[var(--radix-dropdown-menu-trigger-width)]"
            >
              <DropdownMenuRadioGroup
                onValueChange={setRestaurantSize}
                value={restaurantSize}
              >
                {RESTAURANT_SIZES.map((size) => (
                  <DropdownMenuRadioItem key={size.value} value={size.value}>
                    {size.label}
                  </DropdownMenuRadioItem>
                ))}
              </DropdownMenuRadioGroup>
            </DropdownMenuContent>
          </DropdownMenu>
        </Field>
        <Field>
          <FieldLabel htmlFor="onboarding-looking-for">What are you looking for?</FieldLabel>
          <Textarea
            className="min-h-24"
            id="onboarding-looking-for"
            maxLength={600}
            onChange={(event) => setLookingFor(event.target.value)}
            placeholder="Inventory control, AI accounting, forecasting…"
            required
            value={lookingFor}
          />
          <FieldDescription>
            Tell us what matters most and we'll shape your workspace around it.
          </FieldDescription>
        </Field>
      </FieldGroup>
      {error ? (
        <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </p>
      ) : null}
      <div className="flex justify-end">
        <Button disabled={submitting} type="submit">
          {submitting ? "Saving…" : "Continue"}
          <ArrowRight aria-hidden="true" />
        </Button>
      </div>
    </form>
  );

  const teamForm = (
    <form className="flex flex-col gap-6" onSubmit={(event) => void handleTeam(event)}>
      <div className="space-y-2">
        <h1 className="font-display text-2xl font-semibold tracking-tight sm:text-3xl">
          Assign your team
        </h1>
        <p className="text-sm text-app-muted">
          Add the people who will use CTX11. We'll save them to your restaurant so
          they're ready when they join.
        </p>
      </div>
      <div className="space-y-3">
        {team.length > 0 ? (
          <div className="hidden gap-2 px-1 text-xs font-medium text-app-muted sm:grid sm:grid-cols-[1.1fr_1.3fr_0.9fr_auto]">
            <span>Name</span>
            <span>Email</span>
            <span>Role</span>
            <span className="w-9" />
          </div>
        ) : (
          <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-app-border px-4 py-6 text-center">
            <Users aria-hidden="true" className="size-5 text-app-muted" />
            <p className="text-sm text-app-muted">
              No team members added yet. Add them now or invite them later.
            </p>
          </div>
        )}
        {team.map((member, index) => (
          <div
            className="grid gap-2 rounded-xl border border-app-border bg-app-hover p-3 sm:grid-cols-[1.1fr_1.3fr_0.9fr_auto] sm:items-center"
            key={member.id}
          >
            <Input
              aria-label={`Team member ${index + 1} name`}
              onChange={(event) => updateTeamMember(member.id, "name", event.target.value)}
              placeholder="Name"
              value={member.name}
            />
            <Input
              aria-label={`Team member ${index + 1} email`}
              onChange={(event) => updateTeamMember(member.id, "email", event.target.value)}
              placeholder="Email"
              type="email"
              value={member.email}
            />
            <div className="relative">
              <Input
                aria-label={`Team member ${index + 1} role`}
                className="pr-8"
                onChange={(event) => updateTeamMember(member.id, "role", event.target.value)}
                placeholder="Select or type role"
                value={member.role}
              />
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <button
                    aria-label={`Choose a preset role for team member ${index + 1}`}
                    className="absolute inset-y-0 right-0 flex w-8 items-center justify-center rounded-r-md text-app-muted transition-colors hover:text-app-fg focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
                    type="button"
                  >
                    <ChevronDown aria-hidden="true" className="size-4" />
                  </button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-44">
                  {TEAM_ROLES.map((role) => (
                    <DropdownMenuItem
                      key={role}
                      onSelect={() => updateTeamMember(member.id, "role", role)}
                    >
                      {role}
                      {member.role === role ? (
                        <Check aria-hidden="true" className="ml-auto" />
                      ) : null}
                    </DropdownMenuItem>
                  ))}
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
            <Button
              aria-label={`Remove ${member.name || `team member ${index + 1}`}`}
              className="justify-self-end text-app-muted hover:text-app-danger"
              onClick={() =>
                setTeam((current) =>
                  current.filter((item) => item.id !== member.id),
                )
              }
              size="icon"
              type="button"
              variant="ghost"
            >
              <Trash2 aria-hidden="true" />
            </Button>
          </div>
        ))}
        <Button
          className="w-full sm:w-auto"
          onClick={() => setTeam((current) => [...current, createMember()])}
          type="button"
          variant="outline"
        >
          <Plus aria-hidden="true" />
          Add team member
        </Button>
      </div>
      {error ? (
        <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </p>
      ) : null}
      <div className="flex items-center justify-between gap-3">
        <Button
          disabled={submitting}
          onClick={() => {
            setError(null);
            setStep(0);
          }}
          type="button"
          variant="ghost"
        >
          <ArrowLeft aria-hidden="true" />
          Back
        </Button>
        <Button disabled={submitting} type="submit">
          {submitting ? "Saving…" : "Continue"}
          <ArrowRight aria-hidden="true" />
        </Button>
      </div>
    </form>
  );

  const confirmation = (
    <div className="flex flex-col gap-6">
      <div className="flex items-start gap-3 rounded-xl border border-app-border bg-app-hover p-4">
        <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-app-panel text-app-muted">
          <Store aria-hidden="true" className="size-4" />
        </div>
        <div className="min-w-0">
          <p className="truncate font-medium">
            {restaurantName.trim() || "Your restaurant"}
          </p>
          <p className="mt-0.5 text-sm text-app-muted">
            {selectedSize?.label ?? "Restaurant"}
            {" · "}
            {team.length} team member{team.length === 1 ? "" : "s"}
          </p>
        </div>
      </div>
      <div className="rounded-2xl border border-app-border bg-app-hover p-2 sm:p-3">
        <div className="grid grid-cols-3 gap-2">
          {VALUE_PROPS.map(({ icon: Icon, title, body }) => (
            <div
              className="min-w-0 rounded-xl border border-app-border bg-app-panel p-2 shadow-sm sm:p-4"
              key={title}
            >
              <Icon
                aria-hidden="true"
                className="size-3.5 text-app-accent-strong sm:size-4"
              />
              <p className="mt-2 text-[0.6875rem] leading-tight font-semibold break-words sm:mt-3 sm:text-sm">
                {title}
              </p>
              <p className="mt-1 text-[0.625rem] leading-snug text-app-muted break-words sm:text-xs sm:leading-relaxed">
                {body}
              </p>
            </div>
          ))}
        </div>
        <div className="flex items-start gap-2.5 px-2 py-3 sm:px-3 sm:py-4">
          <Clock
            aria-hidden="true"
            className="mt-0.5 size-4 shrink-0 text-app-accent-strong"
          />
          <div className="min-w-0">
            <p className="font-display text-sm font-semibold sm:text-base">CTX11 AI</p>
            <p className="mt-0.5 text-xs leading-snug text-app-muted sm:text-sm">
              An employee which runs round the clock to serve your need.
            </p>
          </div>
        </div>
      </div>
      {error ? (
        <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </p>
      ) : null}
      <Button
        className="w-full"
        disabled={submitting}
        onClick={() => void handleFinish()}
        type="button"
      >
        {submitting ? "Opening workspace…" : "Enter workspace"}
        <ArrowRight aria-hidden="true" />
      </Button>
    </div>
  );

  return (
    <div className="flex min-h-svh flex-col bg-app-bg text-app-fg">
      <div className="fixed top-5 left-5 z-20">
        <BrandLink />
      </div>
      <div className="fixed top-5 right-5 z-20">
        <ThemeToggle />
      </div>
      <main className="flex flex-1 items-center justify-center px-6 pt-24 pb-10 md:px-10">
        <div className="w-full max-w-2xl">
          <div className="mb-5 space-y-3">
            <div className="flex items-center justify-between gap-4 text-[0.7rem] font-semibold tracking-[0.18em] text-app-muted uppercase">
              <span>
                Step {step + 1} of {STEPS.length}
              </span>
              <span>{STEPS[step].label}</span>
            </div>
            <div aria-hidden="true" className="flex gap-1.5">
              {STEPS.map((item, index) => (
                <span
                  className={cn(
                    "h-1 flex-1 rounded-full transition-colors",
                    index <= step ? "bg-app-accent" : "bg-app-border",
                  )}
                  key={item.label}
                />
              ))}
            </div>
          </div>
          <section className="rounded-2xl border border-app-border bg-app-panel p-6 shadow-sm sm:p-8">
            {loading ? (
              <div className="flex min-h-72 items-center justify-center text-sm text-app-muted">
                Loading your setup…
              </div>
            ) : (
              <AnimatePresence mode="wait">
                <motion.div
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: -18 }}
                  initial={{ opacity: 0, x: 18 }}
                  key={step}
                  transition={{ duration: 0.22, ease: [0.23, 1, 0.32, 1] }}
                >
                  {step === 0 ? detailsForm : step === 1 ? teamForm : confirmation}
                </motion.div>
              </AnimatePresence>
            )}
          </section>
        </div>
      </main>
    </div>
  );
}
