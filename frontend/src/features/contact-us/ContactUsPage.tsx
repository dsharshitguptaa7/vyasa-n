import React, { useCallback, useEffect, useState } from 'react';
import {
  AppIcon,
  Button,
  EmptyState,
  ErrorState,
  Input,
  LoadingState,
  PageContainer,
} from '@vyasa/ui';
import { contactUsService } from '../../services/contactUsService';
import { PublicWebsiteContact } from '../../types/contactUs';
import './ContactUsPage.css';

interface EnquiryFormState {
  name: string;
  email: string;
  subject: string;
  message: string;
  website: string; // Honeypot
}

interface EnquiryFormErrors {
  name?: string;
  email?: string;
  subject?: string;
  message?: string;
}

const INITIAL_FORM: EnquiryFormState = {
  name: '',
  email: '',
  subject: '',
  message: '',
  website: '',
};

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export const ContactUsPage: React.FC = () => {
  const [contacts, setContacts] = useState<PublicWebsiteContact[]>([]);
  const [contactsLoading, setContactsLoading] = useState<boolean>(true);
  const [contactsError, setContactsError] = useState<string | null>(null);

  const [form, setForm] = useState<EnquiryFormState>(INITIAL_FORM);
  const [fieldErrors, setFieldErrors] = useState<EnquiryFormErrors>({});
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [submitSuccess, setSubmitSuccess] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const loadContacts = useCallback(async () => {
    setContactsLoading(true);
    setContactsError(null);
    try {
      const data = await contactUsService.getPublicContacts();
      setContacts(data);
    } catch (err) {
      setContactsError(
        err instanceof Error
          ? err.message
          : 'Unable to load official contacts at this time.'
      );
    } finally {
      setContactsLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    void Promise.resolve().then(() => {
      if (!cancelled) {
        void loadContacts();
      }
    });
    return () => {
      cancelled = true;
    };
  }, [loadContacts]);

  const validateForm = (state: EnquiryFormState): EnquiryFormErrors => {
    const errors: EnquiryFormErrors = {};
    const nameTrimmed = state.name.trim();
    const emailTrimmed = state.email.trim();
    const subjectTrimmed = state.subject.trim();
    const messageTrimmed = state.message.trim();

    if (!nameTrimmed) {
      errors.name = 'Please enter your full name.';
    } else if (nameTrimmed.length < 2 || nameTrimmed.length > 150) {
      errors.name = 'Name must be between 2 and 150 characters.';
    }

    if (!emailTrimmed) {
      errors.email = 'Please enter your email address.';
    } else if (!EMAIL_PATTERN.test(emailTrimmed) || emailTrimmed.length > 255) {
      errors.email = 'Please enter a valid email address.';
    }

    if (!subjectTrimmed) {
      errors.subject = 'Please enter a subject for your enquiry.';
    } else if (subjectTrimmed.length < 3 || subjectTrimmed.length > 250) {
      errors.subject = 'Subject must be between 3 and 250 characters.';
    }

    if (!messageTrimmed) {
      errors.message = 'Please enter your enquiry message.';
    } else if (messageTrimmed.length < 10 || messageTrimmed.length > 5000) {
      errors.message = 'Message must be between 10 and 5000 characters.';
    }

    return errors;
  };

  const handleFieldChange = (field: keyof EnquiryFormState, value: string) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    if (field !== 'website' && fieldErrors[field]) {
      setFieldErrors((prev) => ({ ...prev, [field]: undefined }));
    }
    if (submitError) setSubmitError(null);
    if (submitSuccess) setSubmitSuccess(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;

    setSubmitError(null);
    setSubmitSuccess(null);

    const errors = validateForm(form);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setSubmitting(true);
    try {
      const receipt = await contactUsService.submitEnquiry({
        name: form.name.trim(),
        email: form.email.trim(),
        subject: form.subject.trim(),
        message: form.message.trim(),
        website: form.website || undefined,
      });
      setSubmitSuccess(
        `Thank you! Your enquiry "${receipt.subject}" has been received. An acknowledgement has been sent to your email address.`
      );
      setForm(INITIAL_FORM);
      setFieldErrors({});
    } catch (err) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : 'We could not submit your enquiry right now. Please try again shortly.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <PageContainer>
      <div className="vyasa-contact-page">
        <section className="vyasa-contact-hero" aria-labelledby="contact-us-heading">
          <div className="vyasa-contact-hero__eyebrow">
            <AppIcon name="mail" size={16} color="#ecdfba" />
            <span>Chhatrapati Shahu Ji Maharaj University, Kanpur</span>
          </div>
          <h1 id="contact-us-heading" className="vyasa-contact-hero__title">
            Contact VYASAᴺ Administration
          </h1>
          <p className="vyasa-contact-hero__subtitle">
            Connect with authorized VYASAᴺ institutional coordinators or submit an enquiry
            regarding research, incentives, academic governance, or portal assistance.
          </p>
        </section>

        <div className="vyasa-contact-grid">
          {/* Section A: Official Contacts */}
          <section aria-labelledby="official-contacts-heading">
            <div className="vyasa-contact-section-header">
              <h2 id="official-contacts-heading" className="vyasa-contact-section-title">
                Official Contacts
              </h2>
              <p className="vyasa-contact-section-desc">
                Authorized VYASAᴺ officials and institutional desk contacts.
              </p>
            </div>

            {contactsLoading ? (
              <LoadingState message="Loading official contacts..." />
            ) : contactsError ? (
              <ErrorState
                title="Unable to load contacts"
                message={contactsError}
                onRetry={loadContacts}
              />
            ) : contacts.length === 0 ? (
              <EmptyState
                title="No official contacts listed"
                description="Official contact details have not been published yet. Please use the enquiry form to reach the VYASAᴺ administration team."
              />
            ) : (
              <div className="vyasa-official-contacts-list">
                {contacts.map((contact) => (
                  <article key={contact.id} className="vyasa-official-contact-card">
                    <h3 className="vyasa-official-contact-card__name">{contact.name}</h3>
                    <p className="vyasa-official-contact-card__designation">
                      {contact.designation}
                    </p>
                    <a
                      href={`mailto:${contact.email}`}
                      className="vyasa-official-contact-card__email"
                    >
                      <AppIcon name="mail" size={15} />
                      <span>{contact.email}</span>
                    </a>
                  </article>
                ))}
              </div>
            )}
          </section>

          {/* Section B: Send an Enquiry */}
          <section aria-labelledby="send-enquiry-heading">
            <div className="vyasa-enquiry-card">
              <div className="vyasa-contact-section-header">
                <h2 id="send-enquiry-heading" className="vyasa-contact-section-title">
                  Send an Enquiry
                </h2>
                <p className="vyasa-contact-section-desc">
                  Submit your question or request below. Our team will review and respond via email.
                </p>
              </div>

              {submitSuccess && (
                <div
                  className="vyasa-enquiry-banner vyasa-enquiry-banner--success"
                  role="status"
                  aria-live="polite"
                >
                  <AppIcon name="check-circle" size={18} color="#059669" />
                  <span>{submitSuccess}</span>
                </div>
              )}

              {submitError && (
                <div
                  className="vyasa-enquiry-banner vyasa-enquiry-banner--error"
                  role="alert"
                >
                  <AppIcon name="alert-circle" size={18} color="#dc2626" />
                  <span>{submitError}</span>
                </div>
              )}

              <form onSubmit={handleSubmit} className="vyasa-enquiry-form" noValidate>
                {/* Honeypot field for spam bots */}
                <div className="vyasa-enquiry-honeypot" aria-hidden="true">
                  <label htmlFor="enquiry-website">Website</label>
                  <input
                    id="enquiry-website"
                    name="website"
                    type="text"
                    tabIndex={-1}
                    autoComplete="off"
                    value={form.website}
                    onChange={(e) => handleFieldChange('website', e.target.value)}
                  />
                </div>

                <Input
                  label="Full Name"
                  name="name"
                  type="text"
                  required
                  maxLength={150}
                  placeholder="Enter your full name"
                  value={form.name}
                  onChange={(e) => handleFieldChange('name', e.target.value)}
                  error={fieldErrors.name}
                  disabled={submitting}
                />

                <Input
                  label="Email Address"
                  name="email"
                  type="email"
                  required
                  maxLength={255}
                  placeholder="you@example.com"
                  value={form.email}
                  onChange={(e) => handleFieldChange('email', e.target.value)}
                  error={fieldErrors.email}
                  disabled={submitting}
                />

                <Input
                  label="Subject"
                  name="subject"
                  type="text"
                  required
                  maxLength={250}
                  placeholder="Brief subject of your enquiry"
                  value={form.subject}
                  onChange={(e) => handleFieldChange('subject', e.target.value)}
                  error={fieldErrors.subject}
                  disabled={submitting}
                />

                <div className="vyasa-enquiry-textarea-group">
                  <label htmlFor="enquiry-message" className="vyasa-enquiry-label">
                    Message
                    <span className="vyasa-enquiry-required" aria-hidden="true">
                      *
                    </span>
                  </label>
                  <textarea
                    id="enquiry-message"
                    name="message"
                    required
                    maxLength={5000}
                    placeholder="Write your enquiry details here..."
                    value={form.message}
                    onChange={(e) => handleFieldChange('message', e.target.value)}
                    disabled={submitting}
                    aria-invalid={Boolean(fieldErrors.message)}
                    aria-describedby={
                      fieldErrors.message ? 'enquiry-message-error' : 'enquiry-message-hint'
                    }
                    className={`vyasa-enquiry-textarea ${
                      fieldErrors.message ? 'vyasa-enquiry-textarea--error' : ''
                    }`}
                  />
                  {fieldErrors.message ? (
                    <p
                      id="enquiry-message-error"
                      className="vyasa-enquiry-field-error"
                      role="alert"
                    >
                      {fieldErrors.message}
                    </p>
                  ) : (
                    <p id="enquiry-message-hint" className="vyasa-enquiry-field-hint">
                      Minimum 10 characters ({form.message.trim().length}/5000)
                    </p>
                  )}
                </div>

                <div className="vyasa-enquiry-actions">
                  <Button
                    type="submit"
                    variant="primary"
                    disabled={submitting}
                  >
                    {submitting ? 'Submitting Enquiry...' : 'Submit Enquiry'}
                  </Button>
                </div>
              </form>
            </div>
          </section>
        </div>
      </div>
    </PageContainer>
  );
};

export default ContactUsPage;
