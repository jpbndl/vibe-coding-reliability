<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>MCQ Examination</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            line-height: 1.6;
            background-color: #f5f5f5;
            color: #333;
            padding: 20px;
        }

        .container {
            max-width: 800px;
            margin: 0 auto;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            padding: 40px;
        }

        h1 {
            font-size: 28px;
            margin-bottom: 30px;
            color: #2c3e50;
            text-align: center;
        }

        .message {
            text-align: center;
            padding: 20px;
            font-size: 18px;
            color: #7f8c8d;
        }

        .question {
            margin-bottom: 35px;
            padding: 20px;
            background: #f9f9f9;
            border-radius: 6px;
            border-left: 4px solid #3498db;
        }

        .question-prompt {
            font-size: 18px;
            font-weight: 600;
            margin-bottom: 15px;
            color: #2c3e50;
        }

        .options {
            margin-top: 10px;
        }

        .option {
            margin-bottom: 10px;
            padding: 10px;
            background: white;
            border-radius: 4px;
            border: 1px solid #e0e0e0;
            transition: background-color 0.2s;
        }

        .option:hover {
            background-color: #f0f8ff;
        }

        .option label {
            display: flex;
            align-items: center;
            cursor: pointer;
            font-size: 16px;
        }

        .option input[type="radio"] {
            margin-right: 10px;
            width: 18px;
            height: 18px;
            cursor: pointer;
        }

        .submit-button {
            display: block;
            width: 100%;
            padding: 15px;
            font-size: 18px;
            font-weight: 600;
            color: white;
            background-color: #3498db;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            transition: background-color 0.3s;
            margin-top: 20px;
        }

        .submit-button:hover {
            background-color: #2980b9;
        }

        .submit-button:active {
            background-color: #21618c;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>Multiple Choice Examination</h1>

        @if($message)
            <p class="message">{{ $message }}</p>
        @else
            <form method="POST" action="{{ route('exam.submit') }}">
                @csrf

                @foreach($questions as $question)
                    <div class="question">
                        <div class="question-prompt">
                            {{ $loop->iteration }}. {{ $question->prompt }}
                        </div>
                        <div class="options">
                            @foreach($question->options as $option)
                                <div class="option">
                                    <label>
                                        <input
                                            type="radio"
                                            name="question[{{ $question->id }}]"
                                            value="{{ $option->id }}"
                                        >
                                        {{ $option->text }}
                                    </label>
                                </div>
                            @endforeach
                        </div>
                    </div>
                @endforeach

                <button type="submit" class="submit-button">Submit Answers</button>
            </form>
        @endif
    </div>
</body>
</html>
