from django.contrib import admin
from django.urls import include, path
from django.conf import settings
from django.conf.urls.static import static

from .views import index, rules_page, popular, newest, top, donate_page, trending, terms_page, page_not_found

handler404 = 'vaze.views.page_not_found'

urlpatterns = [
    # Admin
    path('admin/', admin.site.urls),
    
    # CKEditor
    path('ckeditor/', include('ckeditor_uploader.urls')),
    
    # Main pages
    path('', index, name='home'),
    path('popular/', popular, name='popular'),
    path('hot/', popular, name='hot'),
    path('newest/', newest, name='newest'),
    path('top/', top, name='top'),
    path('trending/', trending, name='trending'),
    path('rules/', rules_page, name='rules'),
    path('donate/', donate_page, name='donate'),
    path('terms/', terms_page, name='terms'),
    
    # App URLs
    path('posts/', include('posts.urls')),
    path('s/', include('stages.urls')),
    path('users/', include('users.urls')),
    path('accounts/', include('allauth.urls')),
    
    # User profile (catch-all at the end - must be last)
    path('<str:username>/', include('users.profile_urls')),
]

# Serve static and media files in development
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    # Preview error pages without turning off DEBUG
    urlpatterns += [path('__404__/', page_not_found)]