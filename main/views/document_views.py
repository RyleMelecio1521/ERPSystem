from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse
from django.contrib import messages
from django.utils import timezone
from django.db.models import Q
from ..models import Document, Employee, TempAccess
import os

def document_tracking(request):
    employee_id = request.session.get('employee_id')
    if not employee_id:
        return redirect('login')
    
    employee = get_object_or_404(Employee, employee_id=employee_id)
    
    # Get search parameters
    search_query = request.GET.get('q', '')
    category_filter = request.GET.get('category', '')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')
    
    # Base queryset - only show documents user has access to
    documents = Document.objects.all()
    
    # Apply filters
    if search_query:
        documents = documents.filter(
            Q(doc_name__icontains=search_query) |
            Q(doc_location__icontains=search_query)
        )
    
    if category_filter:
        documents = documents.filter(doc_category=category_filter)
    
    if start_date:
        documents = documents.filter(doc_date__gte=start_date)
    
    if end_date:
        documents = documents.filter(doc_date__lte=end_date)
    
    context = {
        'employee': employee,
        'documents': documents,
        'category_choices': Document.DOC_CATEGORY_CHOICES,
    }
    
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return render(request, 'main/document_table_body.html', context)
    
    return render(request, 'main/document_tracking.html', context)

def ajax_document_search(request):
    employee_id = request.session.get('employee_id')
    if not employee_id:
        return JsonResponse({'error': 'Not authenticated'}, status=403)
    
    search_query = request.GET.get('q', '')
    category_filter = request.GET.get('category', '')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')
    
    documents = Document.objects.all()
    
    if search_query:
        documents = documents.filter(
            Q(doc_name__icontains=search_query) |
            Q(doc_location__icontains=search_query)
        )
    
    if category_filter:
        documents = documents.filter(doc_category=category_filter)
    
    if start_date:
        documents = documents.filter(doc_date__gte=start_date)
    
    if end_date:
        documents = documents.filter(doc_date__lte=end_date)
    
    context = {
        'documents': documents,
        'category_choices': Document.DOC_CATEGORY_CHOICES,
    }
    
    return render(request, 'main/document_table_body.html', context)

def document_view(request, pk):
    employee_id = request.session.get('employee_id')
    if not employee_id:
        return redirect('login')
    
    employee = get_object_or_404(Employee, employee_id=employee_id)
    document = get_object_or_404(Document, pk=pk)
    
    context = {
        'employee': employee,
        'document': document,
    }
    
    return render(request, 'main/document_view.html', context)

def serve_pdf(request, pk):
    document = get_object_or_404(Document, pk=pk)
    
    # Basic access control - you can enhance this based on doc_access
    if document.doc_file:
        response = HttpResponse(document.doc_file.read(), content_type='application/pdf')
        response['Content-Disposition'] = f'inline; filename="{document.doc_file.name}"'
        return response
    
    return HttpResponse("File not found", status=404)

def document_approve_list(request):
    employee_id = request.session.get('employee_id')
    if not employee_id:
        return redirect('login')
    
    employee = get_object_or_404(Employee, employee_id=employee_id)
    
    # Only show documents for review to admins
    if employee.role not in ['Admin', 'SuperAdmin']:
        messages.error(request, "Access denied.")
        return redirect('staff_dashboard')
    
    documents = Document.objects.filter(doc_status="For Review")
    
    context = {
        'employee': employee,
        'documents': documents,
    }
    
    return render(request, 'main/document_approve_list.html', context)

def document_approve_detail(request, pk):
    employee_id = request.session.get('employee_id')
    if not employee_id:
        return redirect('login')
    
    employee = get_object_or_404(Employee, employee_id=employee_id)
    
    if employee.role not in ['Admin', 'SuperAdmin']:
        messages.error(request, "Access denied.")
        return redirect('staff_dashboard')
    
    document = get_object_or_404(Document, pk=pk)
    temp_access_list = TempAccess.objects.all()
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'approve':
            document.doc_status = 'Approved'
            document.approved_by = employee
            document.doc_category = request.POST.get('doc_category')
            document.doc_date = request.POST.get('doc_date')
            document.doc_location = request.POST.get('doc_location')
            
            # Handle access level
            access_id = request.POST.get('doc_access')
            if access_id:
                document.doc_access = TempAccess.objects.get(access_id=access_id)
                
            document.save()
            messages.success(request, f"Document {document.doc_name} approved successfully!")
            
        elif action == 'reject':
            document.doc_status = 'Rejected'
            document.save()
            messages.warning(request, f"Document {document.doc_name} rejected.")
            
        elif action == 'cancel':
            messages.info(request, "Action cancelled.")
            
        return redirect('document_approve_list')
    
    context = {
        'employee': employee,
        'document': document,
        'temp_access_list': temp_access_list,
    }
    
    return render(request, 'main/document_approve_detail.html', context)

def document_upload(request):
    employee_id = request.session.get('employee_id')
    if not employee_id:
        return redirect('login')
    
    employee = get_object_or_404(Employee, employee_id=employee_id)
    access_choices = TempAccess.objects.all()
    
    if request.method == 'POST':
        try:
            doc_category = request.POST.get('doc_category')
            doc_date = request.POST.get('doc_date')
            doc_location = request.POST.get('doc_location')
            doc_access_id = request.POST.get('doc_access')
            file = request.FILES.get('file')
            
            if not file:
                messages.error(request, "Please select a file to upload.")
                return redirect('staff_dashboard')  # Redirect to staff dashboard
            
            # Create document
            document = Document(
                doc_category=doc_category,
                doc_date=doc_date,
                doc_location=doc_location,
                doc_file=file,
                uploaded_by=employee,
                doc_status="For Review"
            )
            
            if doc_access_id:
                document.doc_access = TempAccess.objects.get(access_id=doc_access_id)
            
            document.save()
            
            messages.success(request, f"Document uploaded successfully! Reference: {document.doc_name}")
            return redirect('staff_dashboard')  # Redirect to staff dashboard after success
            
        except Exception as e:
            messages.error(request, f"Error uploading document: {str(e)}")
            return redirect('staff_dashboard')  # Redirect to staff dashboard on error
    
    # If GET request, redirect to staff dashboard
    return redirect('staff_dashboard')