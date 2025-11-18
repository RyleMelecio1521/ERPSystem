from django.contrib import admin
from .models import Branch, Employee, Category
# Register your models here.

@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ('branch_id', 'name', 'location', 'created_at')
    search_fields = ('name', 'location')
    ordering = ('branch_id',)

@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ('employee_id', 'username', 'first_name', 'last_name', 'email', 'role', 'branch', 'created_at')
    list_filter = ('role', 'branch')
    search_fields = ('username', 'first_name', 'last_name', 'email')
    ordering = ('employee_id',)

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('category_id', 'name', 'description')
    search_fields = ('name',)
    ordering = ('category_id',)
