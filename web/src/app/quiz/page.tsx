import QuizClient from "./QuizClient";
import questionsData from "@/data/questions.json";
import { Question } from "@/lib/types";
import { Suspense } from "react";

export default function QuizPage() {
    // Pass the data to the client component
    return (
        <Suspense fallback={<div className="min-h-screen flex items-center justify-center font-mono text-muted-foreground animate-pulse">Initializing Quiz...</div>}>
            <QuizClient allQuestions={questionsData as Question[]} />
        </Suspense>
    );
}
