"""
invites/serializers.py
───────────────────────
"""

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers
from .models import Invite


class InviteSerializer(serializers.ModelSerializer):
    test_title = serializers.CharField(source="test.title", read_only=True)
    test_job_role = serializers.CharField(source="test.job_role", read_only=True)
    invite_url = serializers.SerializerMethodField()
    job_title = serializers.CharField(source="job.title", read_only=True, default=None)
    # The exam session (if they started) — for the "Review" link on Live
    session_id = serializers.SerializerMethodField()

    def get_session_id(self, obj):
        session = getattr(obj, "session", None)
        return session.id if session else None

    def to_representation(self, obj):
        data = super().to_representation(obj)
        # A finished test is "submitted", whatever the invite's own label says
        session = getattr(obj, "session", None)
        if session is not None and session.status in ("submitted", "timed_out", "reviewed"):
            data["status"] = "submitted"
        elif session is None and data["status"] == "pending" and obj.expires_at < timezone.now():
            data["status"] = "expired"
        # No phone typed in? Use the one from their job application
        if not data.get("candidate_phone"):
            phones = self.context.get("phones") or {}
            email = (obj.candidate_email or "").lower()
            data["candidate_phone"] = phones.get((obj.job_id, email)) or phones.get((None, email)) or ""
        return data

    class Meta:
        model = Invite
        fields = (
            "id", "test", "test_title", "test_job_role", "job", "job_title", "session_id", "candidate_name",
            "candidate_email", "candidate_phone", "token", "status", "expires_at", "opens_at", "wave", "email_failed_at",
            "invite_url", "created_at",
        )
        read_only_fields = (
            "token", "status", "expires_at", "created_at", "invite_url"
        )

    def get_invite_url(self, obj):
        return f"{settings.FRONTEND_URL}/c/{obj.token}"


class SingleInviteCreateSerializer(serializers.Serializer):
    """Validates a single invite creation request."""

    test_id = serializers.IntegerField()
    candidate_name = serializers.CharField(max_length=255)
    candidate_email = serializers.EmailField()
    candidate_phone = serializers.CharField(max_length=50, required=False, allow_blank=True)
    expires_at = serializers.DateTimeField(required=False)
    opens_at = serializers.DateTimeField(required=False, allow_null=True)
    job_id = serializers.IntegerField(required=False, allow_null=True)


class BatchInviteCreateSerializer(serializers.Serializer):
    """
    Validates a batch invite request.
    Payload: { "test_id": 1, "candidates": [{"name": "...", "email": "..."}, ...] }
    """

    class CandidateSerializer(serializers.Serializer):
        name = serializers.CharField(max_length=255)
        email = serializers.EmailField()

    test_id = serializers.IntegerField()
    # Checked one by one in the view, so one bad line doesn't fail the batch
    candidates = serializers.ListField(child=serializers.DictField(), allow_empty=False)
    expires_at = serializers.DateTimeField(required=False)
    opens_at = serializers.DateTimeField(required=False, allow_null=True)
    job_id = serializers.IntegerField(required=False, allow_null=True)