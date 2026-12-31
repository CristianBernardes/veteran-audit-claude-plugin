       IDENTIFICATION DIVISION.
       PROGRAM-ID. PAYROLL.
      * Monthly payroll. Reads EMPLOYEE, writes PAYMENT.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT EMPLOYEE-FILE ASSIGN TO "EMPLOYEE"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-EMP-STATUS.
           SELECT PAYMENT-FILE ASSIGN TO "PAYMENT"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-PAY-STATUS.
       DATA DIVISION.
       FILE SECTION.
       FD  EMPLOYEE-FILE.
       01  EMPLOYEE-RECORD.
           05 EMP-ID               PIC 9(6).
           05 EMP-NAME             PIC X(30).
           05 EMP-SALARY           PIC 9(7)V99.
           05 EMP-WORKED-DAYS      PIC 99.
           05 EMP-HIRE-YEAR        PIC 99.
       FD  PAYMENT-FILE.
       01  PAYMENT-RECORD.
           05 PAY-ID               PIC 9(6).
           05 PAY-AMOUNT           PIC 9(5)V99.
       WORKING-STORAGE SECTION.
       01  WS-EMP-STATUS           PIC XX.
       01  WS-PAY-STATUS           PIC XX.
       01  WS-END                  PIC X VALUE "N".
       01  WS-DB-PASSWORD          PIC X(12) VALUE "payroll1987".
       01  WS-CURRENT-YEAR         PIC 99.
       01  WS-SENIORITY            PIC 99.
       01  WS-DAILY                PIC 9(7)V99.
       01  WS-NET                  PIC 9(7)V99.
       PROCEDURE DIVISION.
       0000-MAIN.
           OPEN INPUT EMPLOYEE-FILE
           OPEN OUTPUT PAYMENT-FILE
           ACCEPT WS-CURRENT-YEAR FROM DATE
           PERFORM 1000-READ THRU 3000-EXIT UNTIL WS-END = "Y"
           CLOSE EMPLOYEE-FILE PAYMENT-FILE
           STOP RUN.
       1000-READ.
           READ EMPLOYEE-FILE
               AT END MOVE "Y" TO WS-END
               GO TO 3000-EXIT
           END-READ.
       2000-CALCULATE.
           DIVIDE EMP-SALARY BY EMP-WORKED-DAYS GIVING WS-DAILY
           COMPUTE WS-NET = WS-DAILY * 30 * 0.89
           SUBTRACT EMP-HIRE-YEAR FROM WS-CURRENT-YEAR
               GIVING WS-SENIORITY
           IF WS-SENIORITY > 10
               COMPUTE WS-NET = WS-NET * 1.05
           END-IF
           MOVE EMP-ID TO PAY-ID
           MOVE WS-NET TO PAY-AMOUNT
           WRITE PAYMENT-RECORD.
       3000-EXIT.
           EXIT.
