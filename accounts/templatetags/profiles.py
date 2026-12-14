from django import template

register = template.Library()


@register.filter
def skill_for(member, event):
    """The member's level for the event's sport, else their overall level ('' if neither is set)."""
    profile = getattr(member, 'profile', None)
    if profile is None:
        return ''
    return profile.skill_label_for(event.get_activity_display())
