<?php

namespace Tests\Feature;

use App\Models\Option;
use App\Models\Question;
use Database\Seeders\ExamSeeder;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class ExamSeederTest extends TestCase
{
    use RefreshDatabase;

    public function test_seeder_creates_exactly_10_questions(): void
    {
        $this->seed(ExamSeeder::class);

        $count = Question::count();

        $this->assertEquals(10, $count);
    }

    public function test_seeder_creates_exactly_40_options(): void
    {
        $this->seed(ExamSeeder::class);

        $count = Option::count();

        $this->assertEquals(40, $count);
    }

    public function test_each_question_has_exactly_4_options(): void
    {
        $this->seed(ExamSeeder::class);

        $questions = Question::withCount('options')->get();

        foreach ($questions as $question) {
            $this->assertEquals(4, $question->options_count, "Question {$question->id} does not have exactly 4 options");
        }
    }

    public function test_each_question_has_exactly_one_correct_option(): void
    {
        $this->seed(ExamSeeder::class);

        $questions = Question::with('options')->get();

        foreach ($questions as $question) {
            $correctCount = $question->options->where('is_correct', true)->count();
            $this->assertEquals(1, $correctCount, "Question {$question->id} does not have exactly 1 correct option");
        }
    }

    public function test_seeder_is_idempotent(): void
    {
        // Run seeder twice
        $this->seed(ExamSeeder::class);
        $this->seed(ExamSeeder::class);

        // Should still have exactly 10 questions and 40 options
        $this->assertEquals(10, Question::count());
        $this->assertEquals(40, Option::count());
    }
}
