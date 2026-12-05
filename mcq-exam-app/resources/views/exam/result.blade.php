<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Exam Results</title>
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
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 100vh;
            padding: 20px;
        }

        .container {
            max-width: 600px;
            width: 100%;
            text-align: center;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            padding: 60px 40px;
        }

        .score-icon {
            font-size: 64px;
            margin-bottom: 20px;
        }

        h1 {
            font-size: 32px;
            margin-bottom: 20px;
            color: #2c3e50;
        }

        .score {
            font-size: 48px;
            font-weight: 700;
            color: #3498db;
            margin-bottom: 20px;
        }

        .message {
            font-size: 20px;
            color: #7f8c8d;
            margin-bottom: 40px;
        }

        .retake-link {
            display: inline-block;
            padding: 15px 40px;
            font-size: 18px;
            font-weight: 600;
            color: white;
            background-color: #3498db;
            text-decoration: none;
            border-radius: 6px;
            transition: background-color 0.3s;
        }

        .retake-link:hover {
            background-color: #2980b9;
        }

        .retake-link:active {
            background-color: #21618c;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="score-icon">🎓</div>
        <h1>Exam Complete!</h1>
        <div class="score">{{ $correctCount }} out of {{ $totalCount }}</div>
        <p class="message">
            @if($correctCount == $totalCount)
                Perfect score! Congratulations on answering all questions correctly!
            @elseif($correctCount >= $totalCount * 0.7)
                Great job! You answered {{ $correctCount }} questions correctly.
            @elseif($correctCount >= $totalCount * 0.5)
                Good effort! You answered {{ $correctCount }} questions correctly.
            @else
                You answered {{ $correctCount }} questions correctly. Keep practicing!
            @endif
        </p>
        <a href="{{ route('exam.show') }}" class="retake-link">Take Another Exam</a>
    </div>
</body>
</html>
