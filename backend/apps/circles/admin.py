from django.contrib import admin

from .models import Circle, Invite, Membership

admin.site.register([Circle, Membership, Invite])
