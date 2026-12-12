from django import forms

from .models import Consultation, Message


class ConsultationForm(forms.ModelForm):
    class Meta:
        model = Consultation
        fields = ('title', 'specialty', 'symptoms', 'duration', 'severity')
        widgets = {'symptoms': forms.Textarea(attrs={
            'rows': 6, 'placeholder': 'Describe your symptoms, medication you take, what you already tried...'})}


class ResponseForm(forms.ModelForm):
    class Meta:
        model = Consultation
        fields = ('response', 'recommendation')
        widgets = {'response': forms.Textarea(attrs={'rows': 6})}
        labels = {'recommendation': 'Does the patient need a real (in-person) consultation?'}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields['recommendation'].required = True
        self.fields['recommendation'].choices = [('', 'Select a recommendation...')] + list(Consultation.Recommendation.choices)
        self.initial['recommendation'] = self.instance.recommendation or ''
        self.fields['response'].required = True


class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ('body',)
        widgets = {'body': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Write a message...'})}
        labels = {'body': ''}
