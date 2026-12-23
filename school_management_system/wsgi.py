"""
WSGI config for school_management_system project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'school_management_system.settings')

application = get_wsgi_application()

# পুরোনো grace নতুন নিয়মে ঠিক করা (একবার ঠিক হয়ে গেলে এই দুই লাইন মুছে দেওয়া যায়)
from exam_mm_result_archive.fix_grace import start_in_background
start_in_background()
