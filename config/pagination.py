from rest_framework.filters import OrderingFilter
from rest_framework.pagination import PageNumberPagination


class SmartConnectPagination(PageNumberPagination):
    """Paginación estándar de 10 registros por página, configurable con ?page_size= (máx. 100)."""

    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


class StableOrderingFilter(OrderingFilter):
    """Aplica ordenamiento dinámico y agrega desempate estable por id."""

    def get_ordering(self, request, queryset, view):
        ordering = super().get_ordering(request, queryset, view)
        if not ordering:
            return ordering
        result = list(ordering)
        if "id" not in result and "-id" not in result:
            tie_breaker = "-id" if result[0].startswith("-") else "id"
            result.append(tie_breaker)
        return result
