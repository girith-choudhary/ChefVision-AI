"use client";

import { useEffect, useState, type FormEvent } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import SmoothTab from "@/components/kokonutui/smooth-tab";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { apiRequest } from "@/lib/api";
import { cn } from "@/lib/utils";

type Mode = "login" | "signup";

type RestaurantOption = {
  id: number;
  name: string;
};

const selectClassName =
  "h-9 w-full min-w-0 rounded-md border border-input bg-transparent px-3 py-1 text-base shadow-xs outline-none transition-[color,box-shadow] focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 dark:bg-input/30";

export function LoginForm({ className, ...props }: React.ComponentProps<"div">) {
  const { login, signup } = useAuth();
  const [mode, setMode] = useState<Mode>("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [restaurants, setRestaurants] = useState<RestaurantOption[]>([]);
  const [restaurantId, setRestaurantId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let cancelled = false;

    void (async () => {
      try {
        const response = await apiRequest("/auth/restaurants/available");
        if (!response.ok || cancelled) return;
        const payload = (await response.json()) as RestaurantOption[];
        if (cancelled) return;
        setRestaurants(payload);
        setRestaurantId((current) => current ?? payload[0]?.id ?? null);
      } catch {}
    })();

    return () => {
      cancelled = true;
    };
  }, []);

  const onSubmit = async (event: FormEvent<HTMLFormElement>, submitMode: Mode) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (submitMode === "login") {
        await login(username.trim(), password);
      } else if (restaurantId === null) {
        setError("Select a restaurant");
      } else {
        await signup(username.trim(), password, restaurantId);
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Something went wrong");
    } finally {
      setSubmitting(false);
    }
  };

  const renderForm = (formMode: Mode) => (
    <form onSubmit={(event) => void onSubmit(event, formMode)}>
      <FieldGroup>
        <Field>
          <FieldLabel htmlFor={`${formMode}-username`}>Username</FieldLabel>
          <Input
            autoComplete="username"
            id={`${formMode}-username`}
            maxLength={64}
            minLength={3}
            onChange={(event) => setUsername(event.target.value)}
            placeholder="chef"
            required
            value={username}
          />
        </Field>
        <Field>
          <FieldLabel htmlFor={`${formMode}-password`}>Password</FieldLabel>
          <Input
            autoComplete={formMode === "login" ? "current-password" : "new-password"}
            id={`${formMode}-password`}
            maxLength={128}
            minLength={8}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="••••••••"
            required
            type="password"
            value={password}
          />
        </Field>
        {formMode === "signup" && (
          <Field>
            <FieldLabel htmlFor="signup-restaurant">Restaurant</FieldLabel>
            <select
              className={selectClassName}
              id="signup-restaurant"
              onChange={(event) => setRestaurantId(Number(event.target.value))}
              required
              value={restaurantId ?? ""}
            >
              {restaurants.length === 0 && <option value="">No restaurants available</option>}
              {restaurants.map((restaurant) => (
                <option key={restaurant.id} value={restaurant.id}>
                  {restaurant.name}
                </option>
              ))}
            </select>
          </Field>
        )}
        {error && formMode === mode && (
          <p className="rounded-md bg-destructive/10 px-3 py-2 text-destructive">{error}</p>
        )}
        <Field>
          <Button disabled={submitting} type="submit">
            {submitting ? "Please wait…" : formMode === "login" ? "Log in" : "Create account"}
          </Button>
        </Field>
      </FieldGroup>
    </form>
  );

  return (
    <div className={cn("flex flex-col gap-6", className)} {...props}>
      <Card>
        <CardHeader className="text-center">
          <CardTitle className="text-xl">
            {mode === "login" ? "Welcome back" : "Create your account"}
          </CardTitle>
          <CardDescription>
            {mode === "login"
              ? "Log in to your ChefVision workspace"
              : "Pick a restaurant and start managing it"}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <SmoothTab
            items={[
              { id: "login", title: "Log in", content: renderForm("login") },
              { id: "signup", title: "Sign up", content: renderForm("signup") },
            ]}
            label="Authentication"
            onChange={(tabId) => {
              setMode(tabId as Mode);
              setError(null);
            }}
            value={mode}
          />
        </CardContent>
      </Card>
    </div>
  );
}
