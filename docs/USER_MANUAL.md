# Secure Helpdesk System: User Manual

**Application:** <https://helpdesk-ticket-system-kncm.onrender.com/>

## Contents

1. [Introduction](#1-introduction)
2. [Access and login](#2-access-and-login)
3. [Ordinary User guide](#3-ordinary-user-guide)
4. [Administrator guide](#4-administrator-guide)
5. [Example workflow](#5-example-workflow)
6. [Validation, messages and common problems](#6-validation-messages-and-common-problems)
7. [Screenshots](#7-screenshots)
8. [Limitations and further information](#8-limitations-and-further-information)

---

## 1. Introduction

This guide explains how to use the Secure Helpdesk System to raise, track and manage IT support tickets. It is written for university markers and demonstration users.

The system was developed for a university project that addresses a genuine support-ticket problem within Fujitsu. The public website is a demonstration, not Fujitsu's production system.

There are two roles:

| Role | What they can do |
|---|---|
| **User** | Create tickets, manage their own tickets and follow their progress |
| **Admin** | View and manage every ticket, including its status |

Before you start:

- **Use made-up information only.** Do not enter real names, email addresses, work details or passwords that you use elsewhere.
- **Allow time for the first page.** The website uses free hosting, so it can take about a minute to open after a quiet period.

---

## 2. Access and login

Open <https://helpdesk-ticket-system-kncm.onrender.com/>. The home page has a **Login** button and a **Register** button.

If you are already logged in, this address opens your dashboard instead.

### Register as a User

1. Select **Register**, then **User**.
2. Enter a **Username**, **Email** and **Password**. A made-up address such as `sam@example.com` is suitable.
3. Select **Register**.
4. The User Login page opens with the message "User registration successful. Please login."

The password needs at least 8 characters, including an uppercase letter, a lowercase letter, a digit and a special character such as `!`.

### Log in

1. On the home page, select **Login**, then choose **User** or **Admin**.
2. Enter your username exactly as you registered it, and your password.
3. Select **Login**. Your dashboard opens.

Each role has its own login page. An Admin account does not work on the User login page, and a User account does not work on the Admin login page.

### Administrator access

There are two different private values:

| Value | Purpose |
|---|---|
| **Admin registration code** | Needed once, to create a new Admin account |
| **Admin password** | Belongs to one existing Admin account and is used each time it logs in |

**University markers** can use a prepared demonstration Admin account, if one has been supplied:

1. Find the username and password in the private university submission. They are not published in this guide.
2. On the home page, select **Login**, then **Admin**.
3. Enter those details and select **Login**.

You do not need the registration code to use a prepared account.

**To create a new Admin account,** select **Register**, then **Admin**. Complete the form, including the **Admin Registration Code**, and select **Register**. The code is private and is not included here.

---

## 3. Ordinary User guide

Register and log in as described in [section 2](#2-access-and-login). The **User Dashboard** then opens and shows your tickets.

You can see and change only your own tickets. Only an administrator can change a ticket's status.

### Create a ticket

1. Select **Create Ticket**.
2. Enter a **Ticket Title** of 3 to 100 characters.
3. Enter a **Description** of at least 10 characters.
4. Choose a **Category**: Software, Hardware, Network, Account or Other.
5. Select **Create Ticket**, or **Cancel** to go back.

The dashboard shows "Ticket created successfully." The new ticket's status is **Open**.

### View a ticket and its status

Each ticket has its own card on the dashboard. **Status** is at the top:

| Status | Label colour |
|---|---|
| Open | Mulberry |
| In Progress | Yellow |
| Closed | Grey |

The title, description and category are below it, followed by **Remarks**. Refresh the page to see changes made by an administrator.

### Edit a ticket

1. Find the ticket's card.
2. Change the title, description or category. These boxes have no labels, but appear in that order.
3. Select **Update Ticket**.

The dashboard shows "Ticket updated successfully."

The title and description cannot be empty or contain only spaces. If the title is not valid, the message is "Title must be between 3 and 100 characters." If the description is too short, it is "Description must be at least 10 characters." Your browser may show its own message first. None of your changes are saved until the problem is corrected.

### Add a remark

1. Under **Remarks**, type in the **Add a remark...** box. The limit is 1,000 characters.
2. Select **Add**.

The remark appears with your username, the date and the time in UTC. Remarks cannot be edited or deleted separately.

### Filter tickets by category

1. Under **Filter by category**, choose a category.
2. Select **Filter**.

To see everything again, choose **All Categories** and select **Filter**. Updating a ticket, deleting one or adding a remark also returns you to the full list.

### Delete a ticket

1. Select **Delete Ticket** on the ticket's card.
2. Check the ticket named in the **Confirm Delete** window.
3. Select **Delete** to remove it, or **Cancel** to keep it.

Deleting a ticket also deletes its remarks. **This cannot be undone.**

### Log out

Select **Logout** at the top of the page. The home page opens.

---

## 4. Administrator guide

Log in through **Login**, then **Admin**. The **Admin Dashboard** opens and shows **All Tickets**, including those created by other users.

**Take care:** changes and deletions affect the ticket owner's record. When testing, use tickets that you created.

### View tickets

Each row in the table is one ticket:

| Column | Contents |
|---|---|
| **ID** | Ticket number |
| **Title & Actions** | Title |
| **Description & Category** | Description and category |
| **Status & Created By** | Status, the owner's username and the delete button |
| **Remarks** | Remarks and a box to add another |

### Edit a ticket

Each part of a ticket is saved with its own button:

| To change | Do this |
|---|---|
| Title | Edit the title and select **Update Title** |
| Description or category | Edit either one and select **Update Desc & Category** |
| Status | Choose a status and select **Update Status** |

Save one part before editing another, because each button saves only its own part.

### Set the status

1. In **Status & Created By**, choose **Open**, **In Progress** or **Closed**.
2. Select **Update Status**.

You can choose any status at any time. For example, a closed ticket can be opened again.

### Add a remark

1. In the **Remarks** column, type in the **Add a remark...** box.
2. Select **Add**.

The ticket's owner can see the remark and your username.

### Create an administrator ticket

1. Select **Create Ticket**.
2. Complete the **Ticket Title**, **Description** and **Category**.
3. Select **Create Ticket**.

The ticket belongs to your Admin account, so ordinary users cannot see it. You cannot create a ticket on behalf of another user.

### Delete a ticket

1. Select **Delete Ticket** in the ticket's row.
2. Check the ticket named in the **Confirm Delete** window.
3. Select **Delete**, or **Cancel** to keep it.

This also deletes the ticket's remarks and cannot be undone.

### Log out

Select **Logout** at the top of the page.

---

## 5. Example workflow

This example shows how the two roles work together. The people and the ticket are made up. It is not a real Fujitsu employee record.

**Employee, using a User account**

1. Log in and select **Create Ticket**.
2. Enter these details, then select **Create Ticket**:
   - **Ticket Title:** VPN does not connect
   - **Description:** The VPN stops at the sign-in step when I work from home.
   - **Category:** Network
3. Check that the ticket appears with the status **Open**, then select **Logout**.

**Administrator, using an Admin account**

4. Log in through **Login**, then **Admin**, and find the ticket.
5. Choose **In Progress** and select **Update Status**.
6. Add the remark "We are checking the VPN service. Please try again in 30 minutes." and select **Add**.
7. Select **Logout**.

**Employee**

8. Log in again as the User.
9. Check that the ticket now shows **In Progress** and the administrator's remark.

To use both roles at the same time, open one of them in a private browser window. Two tabs in the same window share one login.

---

## 6. Validation, messages and common problems

### Rules for each field

| Field | Rule |
|---|---|
| Username | 3 to 80 characters, not already used |
| Email | Valid format, up to 120 characters, not already used |
| Password | At least 8 characters, with an uppercase letter, a lowercase letter, a digit and a special character |
| Ticket title | 3 to 100 characters |
| Description | At least 10 characters |
| Category | One of the listed categories |
| Remark | 1 to 1,000 characters |

Capital letters do not make a username or email different when registering. For example, `Sam` cannot be registered if `sam` exists.

Your browser may show its own message for an empty or invalid field before the form is sent.

### Messages

| Message | What to do |
|---|---|
| "This field is required." | Complete the field |
| "Not a valid choice." | Select a category |
| "Password must contain at least: ..." | Add the types of character listed |
| "Username already taken. Please choose another one." | Choose a different username |
| "Email already registered." | Use a different made-up address, or log in to the existing account |
| "Invalid user credentials." or "Invalid admin credentials." | Check your details and that you chose the correct role |
| "Invalid registration code." | Check the private Admin registration code |
| "Title must be between 3 and 100 characters." | Correct the title; nothing was changed |
| "Description must be at least 10 characters." | Add more detail; an edit that shows this message has not been saved |
| "Comment must be between 1 and 1000 characters." | Shorten the remark, or enter one if it was empty |
| "An unexpected error occurred. Please try again." | Try again; the change was not saved |

### Common problems

| Problem | Explanation |
|---|---|
| The website is slow to open | The free service was asleep. Wait about a minute |
| You are returned to the home page | You are not logged in. Log in and try again |
| **Access Denied** (403) | The page belongs to the other role |
| **Page Not Found** (404) | The address is wrong, or the ticket has already been deleted |
| **Bad Request** (400) | The form's security token is missing or has expired. Go back, refresh the page and submit it again |
| No message appears after logging out | The home page does not show messages. "You have been logged out." may appear on the next login or registration page |

---

## 7. Screenshots

**No screenshots have been added yet.** The spaces below are for genuine screenshots of the live application, using made-up data. The dashboards use the Mulberry theme; the home, login and registration pages use the standard blue and green buttons.

**Screenshot 1: Home page**
> *To be added.* Show the website address and the **Login** and **Register** buttons.

**Screenshot 2: User registration error**
> *To be added.* Show the message for a password that does not meet the rules.

**Screenshot 3: Create a ticket**
> *To be added.* Show the title, description and category before the ticket is created.

**Screenshot 4: User Dashboard**
> *To be added.* Show the status label, category filter, editable fields and remarks.

**Screenshot 5: Filtered tickets**
> *To be added.* Show the User Dashboard with one category selected.

**Screenshot 6: Admin Dashboard**
> *To be added.* Show tickets from more than one user, with the status control and remarks.

**Screenshot 7: Status and remark seen by the User**
> *To be added.* Show **In Progress** and the administrator's remark from [section 5](#5-example-workflow).

**Screenshot 8: Delete confirmation**
> *To be added.* Show the **Confirm Delete** window.

**Screenshot 9: Access denied**
> *To be added.* Show the 403 page when a User opens the Admin Dashboard address.

Screenshots must not show passwords, the Admin registration code or private hosting settings.

---

## 8. Limitations and further information

- **Accounts:** there is no password reset, and no screen for changing or deleting an account. Keep your demonstration password safe.
- **Notifications:** the system does not send emails. Check the dashboard for updates.
- **Mobile use:** the administrator table scrolls sideways on narrow screens, so a computer is easier.
- **Finding tickets:** there is no text search, and the Admin Dashboard has no filter control.
- **Availability:** the free hosting services have usage limits and do not guarantee constant availability.

Further information:

- [README](../README.md): project overview, local setup and tests
- [Design document](DESIGN.md): architecture, data model and design decisions
- [Security evidence](../SECURITY_EVIDENCE.md): how the security controls work and can be demonstrated
