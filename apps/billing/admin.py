from django.contrib import admin

from apps.billing.models import BillingCustomer, StripeCancellation


@admin.register(BillingCustomer)
class BillingCustomerAdmin(admin.ModelAdmin):
    list_display = ("organization", "stripe_customer_id", "email", "created")
    search_fields = ("organization__name", "organization__slug", "stripe_customer_id", "email")
    readonly_fields = ("stripe_customer_id", "created", "modified")


@admin.register(StripeCancellation)
class StripeCancellationAdmin(admin.ModelAdmin):
    list_display = ("organization_name", "stripe_customer_id", "attempts", "next_attempt_at", "completed_at", "created")
    list_filter = ("completed_at",)
    search_fields = ("organization_name", "stripe_customer_id")
    readonly_fields = (
        "stripe_customer_id",
        "organization_id",
        "organization_name",
        "attempts",
        "last_error",
        "completed_at",
        "created",
        "modified",
    )
