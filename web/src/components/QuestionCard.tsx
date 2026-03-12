"use client";

import { useState, useEffect } from "react";
import { Question } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Check, X, AlertCircle } from "lucide-react";
import { InlineMath, BlockMath } from "react-katex";
import "katex/dist/katex.min.css";

interface Props {
    question: Question;
    selectedOption?: string;
    onSelect: (option: string) => void;
    showCorrect?: boolean;
}

export function QuestionCard({ question, selectedOption, onSelect, showCorrect }: Props) {
    const letters = ["A", "B", "C", "D"] as const;

    // Function to render text with potential inline math
    const renderText = (text: string) => {
        if (!text) return "";
        // Simple regex to find content between $ or ` (if we decide to use those)
        // For now, if the question says it has a formula, we can try to render it.
        // However, the model usually outputs LaTeX if prompted.
        // Let's assume the text might contain $...$ or just be plain text for now.
        return <span>{text}</span>;
    };

    return (
        <div className="w-full max-w-3xl mx-auto space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
            <div className="space-y-6">
                <h2 className="text-2xl font-medium leading-tight tracking-tight text-foreground whitespace-pre-wrap">
                    {renderText(question.question_text)}
                </h2>

                {question.diagram_image && (
                    <div className="rounded-2xl overflow-hidden border border-border/40 bg-secondary/10 p-4 flex justify-center">
                        <img
                            src={`/images/${question.diagram_image}`}
                            alt="Question diagram"
                            className="max-h-[300px] object-contain"
                        />
                    </div>
                )}
            </div>

            <div className="grid gap-4">
                {letters.map((letter) => {
                    const isSelected = selectedOption === letter;
                    const isCorrect = showCorrect && question.correct_answer === letter;
                    const isWrong = showCorrect && isSelected && question.correct_answer !== letter;

                    return (
                        <button
                            key={letter}
                            onClick={() => !showCorrect && onSelect(letter)}
                            disabled={showCorrect}
                            className={cn(
                                "group relative flex items-center gap-4 p-5 rounded-xl border text-left transition-all duration-200",
                                "hover:border-primary/20 hover:bg-secondary/20",
                                isSelected && "border-primary bg-secondary/30",
                                isCorrect && "border-green-500 bg-green-500/5",
                                isWrong && "border-red-500 bg-red-500/5",
                                !isSelected && !isCorrect && !isWrong && "border-border/60"
                            )}
                        >
                            <div className={cn(
                                "flex items-center justify-center w-8 h-8 rounded-lg border text-sm font-semibold transition-colors",
                                isSelected ? "bg-primary text-primary-foreground border-primary" : "bg-background border-border group-hover:border-primary/20",
                                isCorrect && "bg-green-500 text-white border-green-500",
                                isWrong && "bg-red-500 text-white border-red-500"
                            )}>
                                {isCorrect ? <Check className="w-4 h-4" /> : isWrong ? <X className="w-4 h-4" /> : letter}
                            </div>

                            <div className="flex-1 space-y-2">
                                <span className="text-lg whitespace-pre-wrap">{question.options[letter as keyof typeof question.options]}</span>
                                {question.option_images?.[letter] && (
                                    <div className="mt-2 rounded-lg overflow-hidden border border-border/20 bg-white p-1 w-fit">
                                        <img
                                            src={`/images/${question.option_images[letter]}`}
                                            alt={`Option ${letter}`}
                                            className="max-h-[100px] object-contain"
                                        />
                                    </div>
                                )}
                            </div>
                        </button>
                    );
                })}
            </div>

            {showCorrect && question.notes && (
                <div className="p-4 rounded-xl border border-border/40 bg-secondary/10 flex gap-3 text-sm text-muted-foreground animate-in fade-in slide-in-from-top-2 duration-300">
                    <AlertCircle className="w-5 h-5 flex-shrink-0 text-primary/40" />
                    <p className="whitespace-pre-wrap">{question.notes}</p>
                </div>
            )}
        </div>
    );
}
