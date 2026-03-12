import Link from "next/link";
import { ArrowRight, BookOpen, Layers } from "lucide-react";

export default function HomePage() {
  return (
    <div className="flex flex-col items-center justify-center min-h-screen px-6 text-center">
      <div className="max-w-2xl w-full space-y-12">
        <div className="space-y-4">
          <h1 className="text-5xl font-medium tracking-tight sm:text-6xl">
            Comp Quiz
          </h1>
          <p className="text-muted-foreground text-lg sm:text-xl leading-relaxed max-w-lg mx-auto">
            Master computer science concepts with our comprehensive MCQ set extracted from expert textbooks.
          </p>
        </div>

        <div className="grid sm:grid-cols-2 gap-6 pt-8">
          <Link
            href="/quiz?mode=100"
            className="group p-8 rounded-2xl border border-border/60 bg-secondary/20 hover:bg-secondary/40 hover:border-primary/20 transition-all text-left space-y-4"
          >
            <div className="p-3 w-fit rounded-xl bg-background border border-border/40 group-hover:border-primary/10 transition-colors">
              <Layers className="w-6 h-6" />
            </div>
            <div>
              <h3 className="text-xl font-medium">Quick Sprint</h3>
              <p className="text-muted-foreground text-sm mt-1">100 random questions to test your speed.</p>
            </div>
            <div className="flex items-center gap-2 text-sm font-medium pt-2 group-hover:text-primary transition-colors">
              Start Quiz <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
            </div>
          </Link>

          <Link
            href="/quiz?mode=full"
            className="group p-8 rounded-2xl border border-border/60 bg-secondary/20 hover:bg-secondary/40 hover:border-primary/20 transition-all text-left space-y-4"
          >
            <div className="p-3 w-fit rounded-xl bg-background border border-border/40 group-hover:border-primary/10 transition-colors">
              <BookOpen className="w-6 h-6" />
            </div>
            <div>
              <h3 className="text-xl font-medium">Full Marathon</h3>
              <p className="text-muted-foreground text-sm mt-1">All 1,365 questions in sequence for the completionists.</p>
            </div>
            <div className="flex items-center gap-2 text-sm font-medium pt-2 group-hover:text-primary transition-colors">
              Start Quiz <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
            </div>
          </Link>
        </div>

        <div className="pt-12 text-muted-foreground text-sm font-mono">
          1365 curated questions · Formula & Diagram support
        </div>
      </div>
    </div>
  );
}
