<?php

namespace App\Http\Controllers;

use App\Models\Question;
use Illuminate\Http\Request;
use Illuminate\Database\QueryException;
use Illuminate\Support\Facades\Log;

class ExamController extends Controller
{
    /**
     * Display all examination questions.
     *
     * GET /exam
     */
    public function show()
    {
        try {
            $questions = Question::with('options')
                ->orderBy('id', 'asc')
                ->get();

            if ($questions->isEmpty()) {
                return view('exam.show', [
                    'questions' => [],
                    'message'   => 'No questions are available at this time.',
                ]);
            }

            return view('exam.show', [
                'questions' => $questions,
                'message'   => null,
            ]);

        } catch (QueryException $e) {
            Log::error('Database error on GET /exam: ' . $e->getMessage());
            return response()->view('exam.unavailable', [], 503);
        }
    }

    /**
     * Process answer submission and calculate score.
     *
     * POST /exam/submit
     */
    public function submit(Request $request)
    {
        try {
            // Retrieve all questions with their options (including is_correct flag)
            $questions = Question::with('options')
                ->orderBy('id', 'asc')
                ->get();

            // Extract submitted answers from request
            $submittedAnswers = $request->input('question', []);

            // Calculate score
            $correctCount = 0;
            $totalCount = $questions->count();

            foreach ($questions as $question) {
                // Check if this question was answered in submission
                if (isset($submittedAnswers[$question->id])) {
                    $submittedOptionId = $submittedAnswers[$question->id];

                    // Find the correct option for this question
                    $correctOption = $question->options->firstWhere('is_correct', true);

                    // If submitted option ID matches correct option ID, increment score
                    if ($correctOption && $submittedOptionId == $correctOption->id) {
                        $correctCount++;
                    }
                }
                // If not answered or invalid option ID, treat as incorrect (no increment)
            }

            // Return result view with score
            return view('exam.result', [
                'correctCount' => $correctCount,
                'totalCount' => $totalCount,
            ]);

        } catch (QueryException $e) {
            Log::error('Database error on POST /exam/submit: ' . $e->getMessage());
            return response()->view('exam.unavailable', [], 503);
        }
    }
}
