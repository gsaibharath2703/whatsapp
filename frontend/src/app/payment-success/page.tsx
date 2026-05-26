import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card, CardTitle, CardDescription } from "@/components/ui/card";

export default function PaymentSuccessPage() {
  return (
    <main className="surface flex min-h-screen items-center justify-center px-6 py-12">
      <Card className="w-full max-w-md text-center">
        <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-full bg-emerald-100 text-3xl text-emerald-700">✓</div>
        <CardTitle>Payment received</CardTitle>
        <CardDescription>Thanks — we&apos;ll reconcile the payment and activate your plan shortly.</CardDescription>
        <Link href="/console/subscription" className="mt-6 inline-block">
          <Button>Return to subscription</Button>
        </Link>
      </Card>
    </main>
  );
}
