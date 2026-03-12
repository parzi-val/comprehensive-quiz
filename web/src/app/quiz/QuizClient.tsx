"use client";

import { useState, useEffect, useMemo } from "react";
import { Question, QuizMode } from "@/lib/types";
import { QuestionCard } from "@/components/QuestionCard";
import { ArrowLeft, ArrowRight, RotateCcw, Home, CheckCircle2 } from "lucide-react";
import { cn } from "@/lib/utils";
import Link from "next/link";
import { useSearchParams } from "next/navigation";

interface Props {
    allQuestions: Question[];
}

export default function QuizClient({ allQuestions }: Props) {
    const searchParams = useSearchParams();
    const mode = (searchParams.get("mode") as QuizMode) || "100";

    const [currentIdx, setCurrentIdx] = useState(0);
    const [answers, setAnswers] = useState<Record<number, string>>({});
    const [isFinished, setIsFinished] = useState(false);
    const [sessionQuestions, setSessionQuestions] = useState<Question[]>([]);

    // Initialize questions
    useEffect(() => {
        if (mode === "100") {
            // Randomly sample 100
            const shuffled = [...allQuestions].sort(() => 0.5 - Math.random());
            setSessionQuestions(shuffled.slice(0, 100));
        } else {
            setSessionQuestions(allQuestions);
            // Load progress from localStorage for full mode
            const saved = localStorage.getItem("quiz_progress_full");
            if (saved) {
                const { idx, ans } = JSON.parse(saved);
                setCurrentIdx(idx);
                setAnswers(ans);
            }
        }
    }, [allQuestions, mode]);

    // Persist progress for full mode
    useEffect(() => {
        if (mode === "full" && sessionQuestions.length > 0) {
            localStorage.setItem("quiz_progress_full", JSON.stringify({
                idx: currentIdx,
                ans: answers
            }));
        }
    }, [currentIdx, answers, mode, sessionQuestions]);

    const currentQuestion = sessionQuestions[currentIdx];
    const progress = sessionQuestions.length > 0 ? ((currentIdx + 1) / sessionQuestions.length) * 100 : 0;

    const handleSelect = (option: string) => {
        setAnswers(prev => ({ ...prev, [currentIdx]: option }));
    };

    const handleNext = () => {
        if (currentIdx < sessionQuestions.length - 1) {
            setCurrentIdx(prev => prev + 1);
        } else {
            setIsFinished(true);
        }
    };

    const handlePrev = () => {
        if (currentIdx > 0) {
            setCurrentIdx(prev => prev - 1);
        }
    };

    const calculateScore = () => {
        let correct = 0;
        sessionQuestions.forEach((q, idx) => {
            if (answers[idx] === q.correct_answer) correct++;
        });
        return correct;
    };

    if (sessionQuestions.length === 0) return null;

    if (isFinished) {
        const score = calculateScore();
        return (
            <div className="min-h-screen flex flex-col items-center justify-center p-6 text-center animate-in fade-in duration-700">
                <div className="max-w-md w-full space-y-8">
                    <div className="space-y-4">
                        <div className="flex justify-center text-green-500">
                            <CheckCircle2 className="w-20 h-20" />
                        </div>
                        <h1 className="text-4xl font-medium tracking-tight">Quiz Complete!</h1>
                        <p className="text-muted-foreground">
                            You've completed the {mode === "100" ? "Sprint" : "Marathon"}.
                        </p>
                    </div>

                    <div className="p-8 rounded-2xl border border-border/60 bg-secondary/20 space-y-2">
                        <div className="text-sm font-mono text-muted-foreground uppercase tracking-wider">Your Score</div>
                        <div className="text-6xl font-medium tabular-nums">
                            {score}<span className="text-2xl text-muted-foreground">/{sessionQuestions.length}</span>
                        </div>
                    </div>

                    <div className="flex flex-col gap-3 pt-4">
                        <Button asChild className="w-full py-6 text-lg rounded-xl">
                            <Link href="/">Back to Home</Link>
                        </Button>
                        <Button
                            variant="outline"
                            className="w-full py-6 text-lg rounded-xl"
                            onClick={() => {
                                setIsFinished(false);
                                setCurrentIdx(0);
                                setAnswers({});
                                if (mode === "full") localStorage.removeItem("quiz_progress_full");
                            }}
                        >
                            <RotateCcw className="w-4 h-4 mr-2" /> Start Over
                        </Button>
                    </div>
                </div>
            </div>
        );
    }

    return (
        <div className="min-h-screen flex flex-col bg-background selection:bg-primary/20">
            {/* Top Navbar */}
            <nav className="sticky top-0 z-50 bg-background/80 backdrop-blur-md border-bottom border-border/40 px-6 py-4">
                <div className="max-w-5xl mx-auto flex items-center justify-between">
                    <Link href="/" className="flex items-center gap-2 text-muted-foreground hover:text-foreground transition-colors font-medium">
                        <Home className="w-4 h-4" />
                        <span className="hidden sm:inline">Home</span>
                    </Link>

                    <div className="flex flex-col items-center gap-1">
                        <span className="text-xs font-mono text-muted-foreground uppercase tracking-widest">
                            Question {currentIdx + 1} of {sessionQuestions.length}
                        </span>
                        <div className="w-48 sm:w-64 h-1.5 bg-secondary/30 rounded-full overflow-hidden">
                            <div
                                className="h-full bg-primary transition-all duration-300 ease-out"
                                style={{ width: `${progress}%` }}
                            />
                        </div>
                    </div>

                    <button
                        onClick={() => setIsFinished(true)}
                        className="text-sm font-medium text-muted-foreground hover:text-foreground transition-colors"
                    >
                        Finish
                    </button>
                </div>
            </nav>

            <main className="flex-1 flex flex-col items-center justify-center p-6 pb-32">
                <QuestionCard
                    question={currentQuestion}
                    selectedOption={answers[currentIdx]}
                    onSelect={handleSelect}
                    showCorrect={!!answers[currentIdx]}
                />
            </main>

            {/* Basic Navigation Footer */}
            <div className="fixed bottom-0 left-0 right-0 p-6 bg-gradient-to-t from-background via-background to-transparent pointer-events-none">
                <div className="max-w-3xl mx-auto w-full flex justify-between pointer-events-auto">
                    <Button
                        variant="outline"
                        onClick={handlePrev}
                        disabled={currentIdx === 0}
                        className="rounded-xl h-12 px-6"
                    >
                        <ArrowLeft className="w-4 h-4 mr-2" /> Previous
                    </Button>

                    <Button
                        onClick={handleNext}
                        disabled={!answers[currentIdx]}
                        className="rounded-xl h-12 px-6"
                    >
                        {currentIdx === sessionQuestions.length - 1 ? "Finish" : "Next"} <ArrowRight className="w-4 h-4 ml-2" />
                    </Button>
                </div>
            </div>
        </div>
    );
}

function Button({ className, variant, asChild, ...props }: any) {
    const Comp = asChild ? "div" : "button";
    return (
        <Comp
            className={cn(
                "inline-flex items-center justify-center font-medium transition-colors disabled:opacity-50 disabled:pointer-events-none",
                variant === "outline" ? "bg-background border border-border hover:bg-secondary/50" : "bg-primary text-primary-foreground hover:bg-primary/90",
                className
            )}
            {...props}
        />
    );
}
