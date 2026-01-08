// src/pages/auth/ConfirmEmail.tsx
import React from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { useAuth } from "@/contexts/AuthContext";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { CheckCircleIcon } from "@heroicons/react/24/outline";

interface ConfirmEmailFormData {
  email: string;
  code: string;
}

const ConfirmEmail: React.FC = () => {
  const { confirmEmail } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ConfirmEmailFormData>({
    defaultValues: {
      email: location.state?.email || "",
    },
  });

  const onSubmit = async (data: ConfirmEmailFormData) => {
    try {
      await confirmEmail(data.email, data.code);
      navigate("/auth/login");
    } catch (error) {
      // Error is handled in the confirmEmail function
    }
  };

  return (
    <div className="w-full max-w-md space-y-8">
      <div>
        <div className="flex justify-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-green-100">
            <CheckCircleIcon className="h-6 w-6 text-green-600" />
          </div>
        </div>
        <h2 className="mt-6 text-center text-3xl font-bold tracking-tight text-gray-900">
          Check your email
        </h2>
        <p className="mt-2 text-center text-sm text-gray-600">
          We've sent a verification code to your email address. Enter the code
          below to confirm your account.
        </p>
      </div>

      <form className="mt-8 space-y-6" onSubmit={handleSubmit(onSubmit)}>
        <div className="space-y-4">
          <Input
            label="Email address"
            type="email"
            autoComplete="email"
            required
            error={errors.email?.message}
            {...register("email", {
              required: "Email is required",
              pattern: {
                value: /\S+@\S+\.\S+/,
                message: "Please enter a valid email address",
              },
            })}
          />

          <Input
            label="Verification code"
            type="text"
            autoComplete="one-time-code"
            required
            error={errors.code?.message}
            helperText="Check your email for the 6-digit verification code"
            {...register("code", {
              required: "Verification code is required",
              minLength: {
                value: 6,
                message: "Verification code must be at least 6 characters",
              },
            })}
          />
        </div>

        <Button type="submit" fullWidth loading={isSubmitting}>
          Verify email
        </Button>

        <div className="text-center space-y-2">
          <p className="text-sm text-gray-600">
            Didn't receive the code?{" "}
            <button
              type="button"
              className="text-blue-600 hover:text-blue-500 font-medium"
              onClick={() => {
                // TODO: Implement resend verification code
              }}
            >
              Resend
            </button>
          </p>
          <Link
            to="/auth/login"
            className="text-sm text-blue-600 hover:text-blue-500"
          >
            Back to sign in
          </Link>
        </div>
      </form>
    </div>
  );
};

export default ConfirmEmail;
