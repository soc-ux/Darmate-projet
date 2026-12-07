output "ses_sender_email" {
  description = "Adresse e-mail expediteur configuree dans SES"
  value       = var.ses_sender_email
}

output "ses_identity_arn" {
  description = "ARN de l'identite SES (vide si non configure)"
  value       = length(aws_ses_email_identity.sender) > 0 ? aws_ses_email_identity.sender[0].arn : ""
}
