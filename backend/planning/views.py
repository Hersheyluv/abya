"""
Planning API views (DRF).

These are thin orchestration layers: a view loads the relevant OutfitPlan /
WardrobeItem rows, calls a function in backend/optimization (never
re-implements solving logic inline), and serializes the result. See
docs/architecture.md for the layering rule and docs/roadmap.md for the phase
in which each of these is actually implemented.
"""
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import OutfitPlan


class PlanListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/plans."""

    permission_classes = [permissions.IsAuthenticated]
    queryset = OutfitPlan.objects.none()  # TODO (Phase 3): add serializer_class

    def get_queryset(self):
        return OutfitPlan.objects.filter(user=self.request.user)


class PlanDetailView(generics.RetrieveAPIView):
    """GET /api/plans/{id}."""

    permission_classes = [permissions.IsAuthenticated]
    queryset = OutfitPlan.objects.none()  # TODO (Phase 3): add serializer_class

    def get_queryset(self):
        return OutfitPlan.objects.filter(user=self.request.user)


class PlanGenerateView(APIView):
    """POST /api/plans/{id}/generate — runs the optimizer (Phase 6) and persists Outfits."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        # TODO (Phase 6): load plan + wardrobe, call
        # optimization.cpsat_model.solve_two_stage(...), persist Outfit/OutfitItem rows,
        # and return the plan's new status (OPTIMAL/FEASIBLE/INFEASIBLE/UNKNOWN).
        return Response({"detail": "not implemented yet"}, status=501)


class PlanLockView(APIView):
    """POST /api/plans/{id}/lock — lock specific garment/day/category assignments."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        # TODO (Phase 6): mark OutfitItem.is_locked / record a lock to feed back
        # into the solver as a fixed x[d,c,g] = 1 constraint on regenerate.
        return Response({"detail": "not implemented yet"}, status=501)


class PlanRegenerateView(APIView):
    """POST /api/plans/{id}/regenerate — re-solve honoring existing locks."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        # TODO (Phase 6): same as generate, but seed locked x[d,c,g] from
        # existing locked OutfitItems before re-solving.
        return Response({"detail": "not implemented yet"}, status=501)


class WardrobeAnalyticsView(APIView):
    """GET /api/analytics/wardrobe — utilization, colour/style distribution, gaps."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        # TODO (Phase 9): aggregate OutfitItem usage per WardrobeItem.
        return Response({"detail": "not implemented yet"}, status=501)


class OptimizerBenchmarkView(APIView):
    """POST /api/optimizer/benchmark — run backtracking vs CP-SAT and compare.

    See backend/optimization/benchmark.py for the actual comparison logic;
    this view only triggers it and returns the resulting report.
    """

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        # TODO (Phase 7): call optimization.benchmark.run_comparison(...)
        return Response({"detail": "not implemented yet"}, status=501)
