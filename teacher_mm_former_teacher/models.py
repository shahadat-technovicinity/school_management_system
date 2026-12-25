from django.db import models


class FormerTeacher(models.Model):
    """সাবেক প্রধান শিক্ষক, শিক্ষক ও স্টাফ।"""
    TYPE_CHOICES = [
        ('head_teacher', 'Head Teacher'),
        ('teacher', 'Teacher'),
        ('staff', 'Staff'),
    ]

    photo = models.ImageField(upload_to='former_teachers/')
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    name = models.CharField(max_length=200)
    designation = models.CharField(max_length=200)  # যেমন: English Teacher, বাংলা শিক্ষক
    from_date = models.DateField()
    to_date = models.DateField()
    phone_number = models.CharField(max_length=20, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-to_date', '-id']  # সবশেষে যিনি ছিলেন তিনি আগে
        verbose_name = 'Former Teacher'

    def __str__(self):
        return f"{self.name} - {self.designation}"
