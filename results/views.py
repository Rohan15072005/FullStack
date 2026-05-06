from django.shortcuts import render
from django.http import HttpResponse
import csv, re
from .models import Student, Course, ResultRecord
from django.db.models import Avg

temp_data = []

def home(request):
    return render(request, 'results/upload.html')


# ---------- UPLOAD ----------
def upload_csv(request):
    return render(request, 'results/upload.html')


# ---------- PREVIEW ----------
def preview_csv(request):
    global temp_data
    temp_data = []

    file = request.FILES['file'].read().decode('utf-8').splitlines()
    reader = csv.reader(file)

    preview = []
    pattern = r'^1JB\d{2}CS\d{3}$'

    for row in reader:
        if len(row) != 4:
            preview.append({'usn':'','name':'','course':'','marks':'','error':True})
            continue

        usn, name, course, marks = row
        error = False

        if not usn or not name or not course or not marks:
            error = True
        elif not re.match(pattern, usn):
            error = True
        elif not marks.isdigit():
            error = True
        else:
            marks = int(marks)
            if marks < 0 or marks > 100:
                error = True

        preview.append({
            'usn': usn,
            'name': name,
            'course': course,
            'marks': marks,
            'error': error
        })

        if not error:
            temp_data.append([usn, name, course, marks])

    return render(request, 'results/preview.html', {'data': preview})


# ---------- SAVE ----------
def save_csv(request):
    # Optional: clear old data (keep if you want fresh uploads each time)
    ResultRecord.objects.all().delete()

    records = []
    seen = set()  # avoid duplicates (same usn+course)

    for row in temp_data:
        try:
            usn, name, course_name, marks = row
        except:
            continue

        # ---- strict checks ----
        if not usn or not name or not course_name:
            continue

        try:
            marks = int(marks)
        except:
            continue

        if marks < 0 or marks > 100:
            continue

        key = (usn, course_name)
        if key in seen:
            continue
        seen.add(key)

        # ---- safe DB ops ----
        student, _ = Student.objects.get_or_create(
            usn=usn,
            defaults={'name': name}
        )
        # keep latest name if changed
        if student.name != name:
            student.name = name
            student.save(update_fields=['name'])

        course, _ = Course.objects.get_or_create(title=course_name)

        records.append(ResultRecord(
            student=student,
            course=course,
            marks=marks
        ))

    if records:
        ResultRecord.objects.bulk_create(records, ignore_conflicts=True)

    return HttpResponse(f"{len(records)} valid records saved.")


# ---------- ANALYTICS ----------
from django.db.models import Avg

def analytics(request):
    results = ResultRecord.objects.select_related('student', 'course').all()

    # average per course
    course_avg_qs = (
        ResultRecord.objects
        .values('course__title')
        .annotate(avg=Avg('marks'))
    )
    avg_dict = {
        item['course__title']: float(item['avg'] or 0)
        for item in course_avg_qs
    }

    data = []

    for r in results:
        avg = avg_dict.get(r.course.title, 0)

        # ---- status vs average ----
        status = "Above" if r.marks >= avg else "Below"

        # ---- rank buckets ----
        if r.marks >= avg + 10:
            rank = "Topper"
        elif r.marks >= avg:
            rank = "Average"
        else:
            rank = "Weak"

        # ---- pass/fail ----
        result = "Pass" if r.marks >= 40 else "Fail"

        data.append({
            'usn': r.student.usn,
            'name': r.student.name,
            'course': r.course.title,
            'marks': r.marks,
            'avg': round(avg, 2),
            'status': status,
            'rank': rank,
            'result': result
        })

    # ---- summary for charts ----
    total = len(data)
    passed = sum(1 for d in data if d['result'] == "Pass")
    failed = total - passed

    return render(request, 'results/analytics.html', {
        'data': data,
        'total': total,
        'passed': passed,
        'failed': failed
    })
# ---------- STUDENT DASHBOARD ----------
def student_dashboard(request):
    usn = request.GET.get('usn')

    student = None
    records = []
    total = passed = failed = 0

    if usn:
        try:
            student = Student.objects.get(usn=usn)
            records = ResultRecord.objects.filter(student=student)

            total = records.count()
            passed = records.filter(marks__gte=40).count()
            failed = total - passed

        except:
            student = None

    return render(request, 'results/student_dashboard.html', {
        'student': student,
        'records': records,
        'total': total,
        'passed': passed,
        'failed': failed
    })