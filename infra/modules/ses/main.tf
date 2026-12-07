# Identite SES pour l'envoi d'e-mails transactionnels (mot de passe oublie, notifications)
# Creee uniquement si ses_sender_email est renseigne dans terraform.tfvars
resource "aws_ses_email_identity" "sender" {
  count = var.ses_sender_email != "" ? 1 : 0
  email = var.ses_sender_email
}
