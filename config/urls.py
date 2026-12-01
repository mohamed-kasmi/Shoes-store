"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from accounts import views as accounts_views
from store import views as store_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/accounts/', include('accounts.urls')),

    # Admin panel (HR back-office)
    path('panel/', include('admin_panel.urls')),

    # Storefront home (kept at the root and also exposed as store:home)
    path('', store_views.HomeView.as_view(), name='home'),
    path('', include('store.urls')),

    # Authentication pages
    path('accounts/login/', accounts_views.login_page, name='login_page'),
    path('accounts/register/', accounts_views.register_page, name='register_page'),
    path('accounts/logout/', accounts_views.logout_page, name='logout_page'),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
